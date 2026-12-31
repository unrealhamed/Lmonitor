"""Lmonitor engine - Drive activity, network adapters and Windows' network usage database (ESE).

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import ctypes
import json
import os
import re
import struct
import subprocess
import threading
import time
from bisect import bisect_right
from collections import namedtuple
import psutil
from lmonitor.engine.base import Logger, Paths, db_open, sys32
from lmonitor.engine.winapi import WinApi
from lmonitor.engine.readers import BackgroundReader


class StorageReader:
    """Drives with size / used / free (cached for a few seconds)."""
    TTL = 5.0

    def __init__(self):
        self._t = 0.0
        self._rows = []

    @staticmethod
    def label(mount):
        """Volume name such as "Windows" ("" when it has none)."""
        try:
            buf = ctypes.create_unicode_buffer(261)
            ok = ctypes.windll.kernel32.GetVolumeInformationW(
                mount, buf, 261, None, None, None, None, 0)
            return buf.value if ok else ""
        except Exception:
            return ""

    def read(self):
        now = time.time()
        if self._t and now - self._t < self.TTL:
            return self._rows
        rows = []
        try:
            parts = psutil.disk_partitions(all=False)
        except Exception:
            parts = []
        for p in parts:
            if "cdrom" in p.opts or "remote" in p.opts or not p.fstype:
                continue  # empty optical slots; network drives (can hang)
            try:
                u = psutil.disk_usage(p.mountpoint)
            except Exception:
                continue
            rows.append({"mount": p.mountpoint, "fs": p.fstype,
                         "label": self.label(p.mountpoint), "total": u.total,
                         "used": u.used, "free": u.free, "pct": u.percent})
        self._rows, self._t = rows, now
        return rows


# =============================================================== Network
class _IfRow2(ctypes.Structure):
    """MIB_IF_ROW2 (1352 bytes): one network interface in Windows' table."""
    _fields_ = [("luid", ctypes.c_uint64), ("index", ctypes.c_ulong),
                ("guid", ctypes.c_byte * 16), ("alias", ctypes.c_wchar * 257),
                ("description", ctypes.c_wchar * 257), ("addr_len", ctypes.c_ulong),
                ("addr", ctypes.c_ubyte * 64), ("mtu", ctypes.c_ulong),
                ("type", ctypes.c_ulong), ("tunnel", ctypes.c_int),
                ("media", ctypes.c_int), ("physical", ctypes.c_int),
                ("access", ctypes.c_int), ("direction", ctypes.c_int),
                ("flags", ctypes.c_ubyte), ("oper", ctypes.c_int), ("admin", ctypes.c_int),
                ("connect", ctypes.c_int), ("netguid", ctypes.c_byte * 16), ("conntype", ctypes.c_int),
                ("tx_speed", ctypes.c_uint64), ("rx_speed", ctypes.c_uint64),
                ("in_octets", ctypes.c_uint64), ("_in", ctypes.c_uint64 * 8),
                ("out_octets", ctypes.c_uint64), ("_out", ctypes.c_uint64 * 8)]


IfInfo = namedtuple("IfInfo", "name recv sent up speed hardware kind", defaults=("",))
IF_KIND = {71: "Wi-Fi", 6: "Ethernet", 243: "Mobile", 244: "Mobile"}     # MIB_IF_ROW2.Type


def interface_table():
    """Every network interface: (name, bytes received, bytes sent, is up, link Mbit/s,
    is hardware). One call to Windows (GetIfTable2) through ctypes, which lets the other
    threads of Lmonitor run while Windows answers. (psutil's network calls keep Python's
    lock for their whole run; with FurMark's CPU burner they took up to 4 s, and every
    part of Lmonitor - the overlays too - stood still that long.)"""
    out = {}
    api = ctypes.windll.iphlpapi
    api.GetIfTable2.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    api.FreeMibTable.argtypes = [ctypes.c_void_p]
    table = ctypes.c_void_p()
    if api.GetIfTable2(ctypes.byref(table)) != 0 or not table.value:
        return out
    try:
        count = ctypes.c_ulong.from_address(table.value).value
        size = ctypes.sizeof(_IfRow2)
        for i in range(count):
            r = _IfRow2.from_address(table.value + 8 + i * size)
            name = r.alias
            if not name:
                continue
            old = out.get(name)                 # filter layers share the adapter's name
            info = IfInfo(name, r.in_octets, r.out_octets, r.oper == 1,
                          int(max(r.rx_speed, r.tx_speed) // 1000000), bool(r.flags & 1),
                          IF_KIND.get(r.type, ""))
            if old is None or (info.hardware and not old.hardware) or info.recv > old.recv:
                out[name] = info
    finally:
        api.FreeMibTable(table)
    return out


class NetworkReader:
    """Download / upload speed of every connected network interface."""

    def __init__(self):
        self.prev = None      # (time, counters)
        self.speeds = {}      # nic -> (down B/s, up B/s)
        self.info = {}        # nic -> (is up, link speed in Mbit/s)
        self.virtual = set()  # adapters that are not real hardware (VPN, tunnels...)
        self._known = None
        self._bg = BackgroundReader(self._read, 1.0, "network")

    @staticmethod
    def _real(name):
        n = name.lower()
        return not (n.startswith("lo") and len(n) <= 3 or "loopback" in n)

    def read(self):
        """Ask for fresh speeds. They are measured on a background thread (Windows'
        network calls get very slow on a fully loaded PC); total() / interfaces() give
        the newest ones."""
        self._bg.poke()

    def _read(self):
        # 1.31.0: the steady clock. With the wall clock (time.time) a clock set back (time sync,
        # time zone) gave a negative gap and the speeds froze until the clock caught up
        now = time.monotonic()
        try:
            table = interface_table()
        except Exception:
            Logger.error("network table")
            table = None
        if not table:                   # 1.31.0: no old speeds shown as live: "--" until it answers
            self.speeds, self.prev = {}, None
            return
        if set(table) != self._known:            # adapters came or went
            self._known = set(table)
            self.virtual = {n for n, t in table.items() if not t.hardware}
        self.info = {n: (t.up, t.speed) for n, t in table.items() if self._real(n)}
        self.kinds = {n: t.kind for n, t in table.items()}
        counters = {n: (t.recv, t.sent) for n, t in table.items()}
        if self.prev is None:
            self.prev = (now, counters)
            return
        dt = now - self.prev[0]
        if dt < 0.2:
            return
        old = self.prev[1]
        self.speeds = {
            n: (max(0.0, (c[0] - old[n][0]) / dt), max(0.0, (c[1] - old[n][1]) / dt))
            for n, c in counters.items() if n in old and self._real(n)}
        self.prev = (now, counters)

    def total(self):
        """(down, up) in bytes/s of the real adapters that are up. A VPN's traffic also
        passes through a real adapter, so adding the virtual ones would count it twice.
        Virtual adapters only count when no real adapter is up."""
        speeds, info = self.speeds, self.info     # (the reading thread puts new ones in their place at any moment)
        if not speeds or self._bg.stale():        # the reading stopped: its last speeds are old
            return None, None
        up_now = [n for n in speeds if info.get(n, (False, 0))[0]]
        use = [n for n in up_now if n not in self.virtual] or up_now
        return sum(speeds[n][0] for n in use), sum(speeds[n][1] for n in use)

    def since_boot(self):
        """(received, sent) bytes of the real adapters that are up, counted by Windows since
        each adapter came up (normally: since start-up). (None, None) before the first reading."""
        prev = self.prev
        if prev is None:
            return None, None
        up = [n for n, (isup, _sp) in self.info.items() if isup and n not in self.virtual]
        c = prev[1]
        return (sum(c[n][0] for n in up if n in c), sum(c[n][1] for n in up if n in c))

    def main_adapter(self):
        """(name, link Mbit/s) of the busiest real adapter that is up, or None."""
        items = [(n, sp, (d or 0) + (u or 0)) for n, sp, d, u in self.interfaces() if n not in self.virtual]
        if not items:
            return None
        n, sp, _ = max(items, key=lambda x: x[2])
        return n, sp

    def interfaces(self):
        """[(name, link Mbit/s, down, up)] for interfaces that are up."""
        speeds = self.speeds
        return [(n, sp, *speeds.get(n, (None, None)))
                for n, (isup, sp) in sorted(self.info.items()) if isup]


# =============================================================== Network usage history
class _ColumnDef(ctypes.Structure):
    _fields_ = [("cbStruct", ctypes.c_ulong), ("columnid", ctypes.c_ulong), ("coltyp", ctypes.c_ulong),
                ("wCountry", ctypes.c_ushort), ("langid", ctypes.c_ushort), ("cp", ctypes.c_ushort),
                ("wCollate", ctypes.c_ushort), ("cbMax", ctypes.c_ulong), ("grbit", ctypes.c_ulong)]


class EseReader:
    """Reads tables of an ESE database file (Windows' own database engine, esent.dll),
    read-only. Used for a copy of Windows' usage database (see NetUsage)."""
    _n = 0

    def __init__(self, path, work_dir):
        self.E = ctypes.WinDLL("esent.dll")
        self.path, self.dir = path, work_dir.rstrip("\\") + "\\"
        self.inst, self.ses, self.db = ctypes.c_size_t(), ctypes.c_size_t(), ctypes.c_uint32()
        self._open = False

    def _ck(self, rc, what):
        if rc < 0:
            raise OSError("%s failed (%d)" % (what, rc))
        return rc

    @staticmethod
    def page_size(path):
        """cbDbPage from the database header (offset 236), 4096 when unreadable."""
        try:
            with open(path, "rb") as f:
                f.seek(236)
                v = int.from_bytes(f.read(4), "little")
            return v if v in (2048, 4096, 8192, 16384, 32768) else 4096
        except OSError:
            return 4096

    def __enter__(self):
        E = self.E
        EseReader._n += 1
        self._ck(E.JetCreateInstanceW(ctypes.byref(self.inst), "lmonitor-%d" % EseReader._n), "instance")
        sp = lambda pid, num, text: self._ck(E.JetSetSystemParameterW(
            ctypes.byref(self.inst), ctypes.c_size_t(0), ctypes.c_ulong(pid), ctypes.c_size_t(num), text),
            "parameter %d" % pid)
        for pid in (0, 1, 2):                         # system / temp / log folder: our work folder
            sp(pid, 0, self.dir)
        sp(34, 0, "Off")                              # no recovery logs: a read-only copy
        sp(64, self.page_size(self.path), None)       # the file's page size
        self._ck(E.JetInit(ctypes.byref(self.inst)), "init")
        self._open = True
        try:
            self._ck(E.JetBeginSessionW(self.inst, ctypes.byref(self.ses), None, None), "session")
            self._ck(E.JetAttachDatabaseW(self.ses, self.path, ctypes.c_ulong(1)), "attach")   # read-only
            self._ck(E.JetOpenDatabaseW(self.ses, self.path, None, ctypes.byref(self.db), ctypes.c_ulong(1)), "open")
        except Exception:
            E.JetTerm(self.inst)                      # let go of the copy (it may be recovered and read again)
            self._open = False
            raise
        return self

    def __exit__(self, *exc):
        E = self.E
        try:
            E.JetCloseDatabase(self.ses, self.db, 0)
            E.JetDetachDatabaseW(self.ses, self.path)
            E.JetEndSession(self.ses, 0)
        finally:
            if self._open:
                E.JetTerm(self.inst)

    def rows(self, table, columns):
        """[{column: raw bytes or None}] of every row."""
        E, t = self.E, ctypes.c_size_t()
        self._ck(E.JetOpenTableW(self.ses, self.db, table, None, 0, ctypes.c_ulong(4), ctypes.byref(t)),
                 "table " + table)
        try:
            ids = {}
            for c in columns:
                cd = _ColumnDef()
                cd.cbStruct = ctypes.sizeof(cd)
                self._ck(E.JetGetTableColumnInfoW(self.ses, t, c, ctypes.byref(cd), ctypes.sizeof(cd), 0),
                         "column " + c)
                ids[c] = cd.columnid
            out, size = [], 65536
            buf, got = ctypes.create_string_buffer(size), ctypes.c_ulong()
            rc = E.JetMove(self.ses, t, ctypes.c_long(-2147483648), 0)      # first row
            while rc >= 0:
                row = {}
                for c, cid in ids.items():
                    r = E.JetRetrieveColumn(self.ses, t, cid, buf, size, ctypes.byref(got), 0, None)
                    row[c] = ctypes.string_at(buf, min(got.value, size)) if r >= 0 and r != 1004 else None  # 1004: null
                out.append(row)
                rc = E.JetMove(self.ses, t, ctypes.c_long(1), 0)
            return out
        finally:
            E.JetCloseTable(self.ses, t)


class NetMeter:
    """Lmonitor's own count of the internet traffic, for the hours Windows has not written
    to its usage records yet (Windows writes them about once an hour, sometimes hours late).

    Once a minute it reads the byte counters of the real network adapters (one cheap call,
    interface_table) and adds what came in / went out to a 5-minute slot. The slots are kept
    for 62 days in %APPDATA%\\Lmonitor\\netmeter.db (written every 5 minutes and at exit).
    Totals only: which program used it is known from Windows' records alone."""
    SLOT = 300
    EVERY = 60.0
    KEEP = 62 * 86400

    def __init__(self, path=None, read=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "netmeter.db")
        self.read = read or interface_table
        self._prev = None
        self._pending = {}                  # slot start -> [down, up] not written yet
        self._saved = time.time()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    @property
    def today_file(self):
        """Today's part of Windows' records, as they were last read (NetUsage.keep_today)."""
        return os.path.splitext(self.path)[0] + "_today.json"

    def _con(self):
        return db_open(self.path, "CREATE TABLE IF NOT EXISTS slots (t INTEGER PRIMARY KEY, down INTEGER, up INTEGER)")

    def clear(self):
        """Forget every count (About > Delete my history)."""
        with self._lock:
            self._pending = {}
            con = self._con()
            try:
                con.execute("DELETE FROM slots")
                con.commit()
            finally:
                con.close()
            try:
                os.remove(self.today_file)
            except OSError:
                pass

    def tick(self, now=None):
        """One reading: the bytes since the last one go to the slot of `now`."""
        now = time.time() if now is None else now
        try:
            cur = {n: (i.recv, i.sent) for n, i in self.read().items() if i.hardware}
        except Exception:
            Logger.error("network meter")
            return
        down = up = 0
        prev, self._prev = self._prev, cur
        if prev is not None:
            for n, (r, s_) in cur.items():
                p = prev.get(n)
                if p is None:
                    continue                 # a new adapter: counted from the next reading
                dr, ds = r - p[0], s_ - p[1]
                if dr >= 0 and ds >= 0:      # a counter that started again is skipped once
                    down += dr
                    up += ds
        if down or up:
            slot = int(now // self.SLOT) * self.SLOT
            with self._lock:
                a = self._pending.setdefault(slot, [0, 0])
                a[0] += down
                a[1] += up
        if now - self._saved >= self.SLOT:
            self.flush(now)

    def flush(self, now=None):
        now = time.time() if now is None else now
        with self._lock:
            items, self._pending = list(self._pending.items()), {}
        self._saved = now
        try:
            con = self._con()
            try:
                con.executemany("INSERT INTO slots (t, down, up) VALUES (?, ?, ?) ON CONFLICT(t) DO UPDATE "
                                "SET down = down + excluded.down, up = up + excluded.up",
                                [(t, d, u) for t, (d, u) in items])
                con.execute("DELETE FROM slots WHERE t < ?", (int(now - self.KEEP),))
                con.commit()
            finally:
                con.close()
        except Exception:
            Logger.error("network meter save")
            with self._lock:                 # keep them for the next try
                for t, (d, u) in items:
                    a = self._pending.setdefault(t, [0, 0])
                    a[0] += d
                    a[1] += u

    def slots(self, since=0.0):
        """[(slot start, down, up)] from `since` on (saved + not yet saved)."""
        out = {}
        try:
            con = self._con()
            try:
                for t, d, u in con.execute("SELECT t, down, up FROM slots WHERE t >= ?", (int(since),)):
                    out[t] = [d, u]
            finally:
                con.close()
        except Exception:
            Logger.error("network meter read")
        with self._lock:
            for t, (d, u) in self._pending.items():
                if t >= since:
                    a = out.setdefault(t, [0, 0])
                    a[0] += d
                    a[1] += u
        return sorted((t, d, u) for t, (d, u) in out.items())

    def start(self):
        if self._thread is not None:
            return

        def loop():
            while not self._stop.is_set():
                self.tick()
                self._stop.wait(self.EVERY)
        self._thread = threading.Thread(target=loop, name="network meter", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self.tick()
            self.flush()


class NetUsage:
    """How much each program downloaded / uploaded, per hour, for the last weeks.

    Windows itself records this (System Resource Usage Monitor, the source of Settings >
    Network > Data usage) about once an hour, for 30 - 60 days, in
    C:\\Windows\\System32\\sru\\SRUDB.dat. Lmonitor reads a copy of it only when the
    Network usage view is opened: nothing runs while you play. Copying the open file needs
    administrator rights and a moment of Windows' Volume Shadow Copy (a few seconds).

    Only real network adapters are counted (Wi-Fi, Ethernet, USB tethering...). Traffic
    through a VPN is counted once, on the real adapter, by the VPN program or by Windows
    itself ("System") - that is what came off the internet connection."""
    SRUM = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "sru", "SRUDB.dat")
    TABLE = "{973F5D5C-1D90-4944-BE8E-24B94231A174}"          # Network Data Usage
    VIRTUAL_TYPES = {24, 53, 131}           # loopback, virtual adapter (VPN), tunnel
    MAX_AGE = 15 * 60                       # s: Windows writes once an hour; reread after this
    SYSTEM = "System (Windows)"
    LIVE = "Counted by Lmonitor"           # after Windows' newest record (see NetMeter)

    def __init__(self, meter=None):
        self.meter = meter
        self.rows = []                      # (local hour start, app, down, up)
        self.loaded = 0.0                   # when it was read (time.time)
        self.tried = 0.0                    # when the last read started, also one that failed
        self.newest = None                  # newest record of Windows (time.time)
        self.error = ""
        self.busy = False
        self.version = 0
        self._lock = threading.Lock()
        self._kept = None                   # today's records of an earlier read (keep_today): {"newest", "rows"}

    # ---- names
    @classmethod
    def app_name(cls, blob, kind):
        """'\\device\\harddiskvolume4\\...\\chrome.exe' -> 'chrome.exe'; a service stays its
        name; '!!svchost.exe!2045/05/31...' -> 'svchost.exe'."""
        if not blob:
            return cls.SYSTEM
        try:
            text = blob.decode("utf-16-le", "replace").rstrip("\x00").strip()
        except Exception:
            return "?"
        if not text:
            return cls.SYSTEM
        if text.startswith("!!"):
            text = text[2:].split("!", 1)[0]
        if "\\" in text:
            return text.rsplit("\\", 1)[-1]
        m = re.match(r"^([\w.\-]+?)_[\d.]+_\w*__\w+$", text)     # a Store app's package name
        if m:
            name = m.group(1)
            return cls.PACKAGES.get(name, name.split(".")[-1] if name.startswith("Microsoft.") else name)
        if text in cls.SERVICES:
            return cls.SERVICES[text]
        return text if kind == 0 else text + " (service)"

    PACKAGES = {"Microsoft.WindowsStore": "Microsoft Store", "Microsoft.GamingApp": "Xbox",
                "Microsoft.XboxGamingOverlay": "Xbox Game Bar"}
    SERVICES = {"DoSvc": "Windows Update (Delivery Optimization)", "wuauserv": "Windows Update",
                "BITS": "Background downloads (BITS)", "UsoSvc": "Windows Update (Orchestrator)",
                "CryptSvc": "Certificates (CryptSvc)", "Dnscache": "DNS (Windows)"}

    @classmethod
    def is_virtual(cls, luid_raw):
        """Interface type from the LUID (its top 16 bits)."""
        if not luid_raw or len(luid_raw) < 8:
            return False
        return (int.from_bytes(luid_raw[:8], "little") >> 48) in cls.VIRTUAL_TYPES

    @staticmethod
    def ole_time(raw):
        """OLE Automation date (days since 1899-12-30, UTC) -> time.time() seconds."""
        days = struct.unpack("<d", raw)[0]
        return (days - 25569.0) * 86400.0

    @classmethod
    def parse(cls, net_rows, id_rows):
        """Raw rows of the two tables -> ([(local hour start, app, down, up)], newest)."""
        names = {}
        for r in id_rows:
            try:
                kind = r["IdType"][0] if r["IdType"] else -1
                idx = struct.unpack("<i", r["IdIndex"])[0]
            except Exception:
                continue
            if kind in (0, 1, 2):
                names[idx] = cls.app_name(r["IdBlob"], kind)
        agg, newest = {}, None
        for r in net_rows:
            try:
                if cls.is_virtual(r["InterfaceLuid"]):
                    continue
                t = cls.ole_time(r["TimeStamp"])
                app = names.get(struct.unpack("<i", r["AppId"])[0], "?")
                up = struct.unpack("<q", r["BytesSent"])[0] if r["BytesSent"] else 0
                down = struct.unpack("<q", r["BytesRecvd"])[0] if r["BytesRecvd"] else 0
            except Exception:
                continue
            if down <= 0 and up <= 0:
                continue
            newest = t if newest is None else max(newest, t)
            # a record covers about the hour before it was written
            lt = time.localtime(t - 1800)
            hour = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, 0, 0, 0, 0, -1))
            k = (hour, app)
            a = agg.get(k)
            agg[k] = (down, up) if a is None else (a[0] + down, a[1] + up)
        return [(h, app, d, u) for (h, app), (d, u) in agg.items()], newest

    # ---- reading Windows' database
    def _copy(self, folder):
        dst = os.path.join(folder, "SRUDB.dat")
        r = subprocess.run([sys32("esentutl.exe"), "/y", self.SRUM, "/vss", "/d", dst],
                           capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=90, creationflags=0x08000000)
        if r.returncode != 0 or not os.path.exists(dst):
            out = (r.stdout + r.stderr).strip().splitlines()
            raise OSError("Windows did not copy its usage database (%s)" % (out[-1] if out else r.returncode))
        return dst

    def _recover(self, folder):
        """The copy is in "dirty shutdown" state (-550: Windows was writing to it when the shadow
        copy was taken). Copy its transaction logs too and let esentutl replay them into the copy
        (soft recovery, the same thing Windows does at start-up); the original is never touched."""
        import glob
        src = os.path.dirname(self.SRUM)
        names = [os.path.basename(f) for f in glob.glob(os.path.join(src, "SRU*.log")) + glob.glob(os.path.join(src, "SRU*.jrs"))
                 + glob.glob(os.path.join(src, "SRU.chk"))]
        for n in names:
            subprocess.run([sys32("esentutl.exe"), "/y", os.path.join(src, n), "/vss", "/d", os.path.join(folder, n)],
                           capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=90, creationflags=0x08000000)
        r = subprocess.run([sys32("esentutl.exe"), "/r", "SRU", "/l" + folder, "/s" + folder, "/d" + folder, "/i", "/o"],
                           cwd=folder, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=120, creationflags=0x08000000)
        return r.returncode == 0

    def _read_copy(self, path, folder):
        with EseReader(path, folder) as db:
            net = db.rows(self.TABLE, ["TimeStamp", "AppId", "InterfaceLuid", "BytesSent", "BytesRecvd"])
            ids = db.rows("SruDbIdMapTable", ["IdType", "IdIndex", "IdBlob"])
        return net, ids

    @staticmethod
    def clean_left(older=600):
        """Copies a read left behind when Lmonitor was closed in the middle of it (about 60 MB each) go away. -> how many"""
        import shutil, tempfile
        n = 0
        try:
            with os.scandir(tempfile.gettempdir()) as it:
                for e in it:
                    if (e.name.startswith("lmonitor_usage_") and e.is_dir(follow_symlinks=False) and not e.is_junction()
                            and time.time() - e.stat(follow_symlinks=False).st_mtime > older):
                        shutil.rmtree(e.path, ignore_errors=True)
                        n += 1
        except OSError:
            Logger.error("network usage clean up")
        return n

    def _load(self):
        import shutil, tempfile
        self.clean_left()
        folder = tempfile.mkdtemp(prefix="lmonitor_usage_")
        try:
            path = self._copy(folder)
            try:
                net, ids = self._read_copy(path, folder)
            except OSError as e:
                if "(-550)" not in str(e):
                    raise
                # dirty copy: replay its logs; if that does not work, a fresh copy a moment later
                if not self._recover(folder):
                    time.sleep(3)
                    shutil.rmtree(folder, ignore_errors=True)
                    os.makedirs(folder, exist_ok=True)
                    path = self._copy(folder)
                    self._recover(folder)
                try:
                    net, ids = self._read_copy(path, folder)
                except OSError as e2:
                    if "(-550)" in str(e2):
                        raise OSError("Windows was busy. Try again in a minute.")
                    raise
            rows, newest = self.parse(net, ids)
            with self._lock:
                self.rows, self.newest, self.loaded, self.error = rows, newest, time.time(), ""
            self.keep_today()
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def refresh(self, force=False):
        """Read again on a worker thread when the data is older than MAX_AGE (or forced).
        -> True when a read started."""
        if self.busy or (not force and self.loaded and time.time() - self.loaded < self.MAX_AGE):
            return False
        if not WinApi.is_admin():
            self.error = "admin"
            self.version += 1
            return False
        self.busy, self.tried = True, time.time()
        self.version += 1

        def work():
            try:
                self._load()
            except Exception as e:
                Logger.error("network usage")
                self.error = "Windows did not answer in time" if isinstance(e, subprocess.TimeoutExpired) else str(e)[:200] or type(e).__name__
            finally:
                self.busy = False
                self.version += 1
        threading.Thread(target=work, name="network usage", daemon=True).start()
        return True

    # ---- views (plain data)
    def forget(self):
        """Lmonitor's own count and the kept part of today go (About > Delete my history)."""
        self.meter.clear()
        self._kept = None

    def keep_today(self):
        """Today's part of Windows' records is kept in a small file: after a restart today's total is whole at once,
        before (or without) a new read of Windows' records."""
        if self.meter is None or not self.newest:
            return
        d0 = self.day_start(time.time())
        try:
            with open(self.meter.today_file, "w", encoding="utf-8") as f:
                json.dump({"newest": self.newest, "rows": [r for r in self.rows if r[0] >= d0]}, f)
        except OSError:
            Logger.error("network: today's records")

    def _kept_today(self, now=None):
        """-> (rows, their newest record) kept earlier today, or None (nothing kept, or from another day)."""
        if self.meter is None:
            return None
        if self._kept is None:
            try:
                with open(self.meter.today_file, encoding="utf-8") as f:
                    k = json.load(f)
                self._kept = {"newest": float(k["newest"]), "rows": [(float(h), str(a), int(d), int(u)) for h, a, d, u in k["rows"]]}
            except (OSError, ValueError, KeyError, TypeError):
                self._kept = {"newest": 0.0, "rows": []}
        d0 = self.day_start(time.time() if now is None else now)
        rows = [r for r in self._kept["rows"] if r[0] >= d0]
        return (rows, self._kept["newest"]) if rows else None

    def _all_rows(self, now=None, first=0.0):
        """The one source of every total (Home, Hardware, Network usage): Windows' records + Lmonitor's own count for the
        time after the newest of them. The one fallback, while Windows' records are not read: today's records kept
        from the last read, and Lmonitor's own count for the rest. first: Lmonitor's own count only from this time on."""
        with self._lock:
            rows, since = list(self.rows), self.newest or 0.0
        kept = None if self.loaded or rows else self._kept_today(now)
        d0 = self.day_start(time.time() if now is None else now)
        if kept:
            rows = list(kept[0])
        if self.meter is not None:
            hours = {}                       # quarter of an hour -> the start of its (local) hour: asked once, not for every slot
            for t, down, up in self.meter.slots(max(since, first)):
                if kept and d0 <= t < kept[1]:
                    continue                 # that part of today is in the kept records
                hour = hours.get(t // 900)
                if hour is None:
                    lt = time.localtime(t)
                    hour = hours[t // 900] = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, 0, 0, 0, 0, -1))
                rows.append((hour, self.LIVE, down, up))
        return rows

    @staticmethod
    def day_start(t):
        lt = time.localtime(t)
        return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))

    def pending(self):
        """Windows' records are about to be read and nothing of today is known from them yet: a total now would be too
        low (only what Lmonitor counted itself)."""
        return not self.loaded and not self.error and WinApi.is_admin() and self._kept_today() is None

    def partial(self):
        """Today's total is only the part known so far: Windows' records are not read yet (it can still grow)."""
        return not self.loaded and not self.error and WinApi.is_admin()

    def today(self, now=None):
        """Today's traffic since midnight -> {"start", "down", "up"}: the one number every page shows."""
        return self.days(1, now)[0]

    def days(self, n, now=None):
        """The last n days (today last): [{start, down, up}]."""
        now = time.time() if now is None else now
        starts, d = [], self.day_start(now)
        for _ in range(n):
            starts.append(d)
            d = self.day_start(d - 43200)            # noon of the day before -> its start
        starts.reverse()
        end = self.day_start(starts[-1] + 129600) if starts else 0.0       # noon of tomorrow -> its start
        out = [{"start": s, "down": 0, "up": 0} for s in starts]
        for hour, _app, down, up in self._all_rows(now, starts[0] if starts else 0.0):
            i = bisect_right(starts, hour) - 1
            if i >= 0 and hour < end:
                out[i]["down"] += down
                out[i]["up"] += up
        return out

    def day(self, start, hour=None):
        """One day: 24 hours [{down, up}] and the programs [{name, down, up}] (of the whole
        day, of one hour 0-23, or of several hours), biggest first."""
        only = None if hour is None else {hour} if isinstance(hour, int) else set(hour)
        hours = [{"down": 0, "up": 0} for _ in range(24)]
        apps, end, clock = {}, self.day_start(start + 129600), {}
        for h, app, down, up in self._all_rows(first=start):
            if not start <= h < end:
                continue
            hh = clock.get(h)
            if hh is None:
                hh = clock[h] = time.localtime(h).tm_hour
            hours[hh]["down"] += down
            hours[hh]["up"] += up
            if only is None or hh in only:
                a = apps.setdefault(app, [0, 0])
                a[0] += down
                a[1] += up
        progs = sorted(({"name": n, "down": d, "up": u} for n, (d, u) in apps.items()),
                       key=lambda p: -(p["down"] + p["up"]))
        return hours, progs


# =============================================================== Battery
