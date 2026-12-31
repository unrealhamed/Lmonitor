"""net.h and text.h against lmonitor/engine/network.py (see same.py).   python native/window/compare_net.py TEST_NET.exe [real: Windows' own records too]"""
import os
import random
import struct
import sys
import tempfile
import time

from same import Same
from lmonitor.backend import Backend
from lmonitor.engine import appinfo as A, network as N


def main():
    r, s = random.Random(46), Same()
    for _ in range(500):
        v = r.choice([None, 0, 512, 1023, 1024, 2560, 1024 ** 2, 1.5 * 1024 ** 3, 125000, 2.5, r.random() * 10 ** r.randrange(0, 14)])
        s.add("text", v, [A.fmt_size(v) if v is not None else "nan KB", A.fmt_rate(v), A.fmt_net(v, "bits"), A.fmt_net(v), A.fmt_value(v), format(v, "+.1f") if v is not None else "+nan", format(v, ",.0f") if v is not None else "nan"]) if v is not None else None
    b = Backend.__new__(Backend)
    b.settings = {"language": "fa"}
    for _ in range(200):
        t, out = 1.7e9 + r.random() * 1e8, []
        for short in (False, True):
            for l in ("fa", "en"):
                b.settings["language"] = l
                out.append(b._date_text(t, short))
        lt = time.localtime(t)
        s.add("date", t, out + [b._hm_time(t), N.NetUsage.day_start(t), time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, 0, 0, 0, 0, -1))])
    NAMES = ["\\device\\harddiskvolume4\\x\\chrome.exe\0", "", "!!svchost.exe!2045/05/31", "Microsoft.WindowsStore_1.2.3.4_x64__8wekyb3d8bbwe", "Microsoft.Foo.Bar_1.2_x__abc", "Spotify.App_1.0_x64__zz", "DoSvc", "wuauserv", "Other", "  "]
    for n in NAMES:
        for k in (0, 1, 2):
            s.add("app", [n, k], N.NetUsage.app_name(n.encode("utf-16-le") if n else b"", k))
    for _ in range(60):
        t, rounds, out, cnt = 100.0, [], [], {}
        rd = N.NetworkReader()
        now = [0.0]
        N.time.monotonic, keep = (lambda: now[0]), N.time.monotonic
        for _ in range(8):
            t += r.choice([.5, 1, 1, 2])
            rows = {}
            for n, up, sp, hw, kind in (("Wi-Fi", r.random() < .9, 866, True, "Wi-Fi"), ("Ethernet", r.random() < .4, 1000, True, "Ethernet"), ("VPN", True, 100, False, ""), ("Loopback 1", True, 0, False, ""), ("lo", True, 0, False, "")):
                if r.random() < .85:
                    c = cnt.setdefault(n, [5, 7])
                    c[0] += r.randrange(0, 9 ** 7) if r.random() < .95 else -c[0]
                    c[1] += r.randrange(0, 9 ** 6)
                    rows[n] = N.IfInfo(n, c[0], c[1], up, sp, hw, kind)
            if r.random() < .05:
                rows = {}
            now[0] = t
            N.interface_table = lambda: rows
            rd._read()
            m = rd.main_adapter() if rd.info else None
            rounds.append([t, [list(x) for x in rows.values()]])
            out.append([rd.total(), rd.since_boot(), m, rd.interfaces()] if rows else [[None, None], [None, None], None, []])
        N.time.monotonic = keep
        s.add("speed", rounds, out)
    tmp = tempfile.mkdtemp(prefix="lmonitor_same_")
    keep = time.time
    for i in range(50):
        now = float(r.randrange(1_790_000_000, 1_798_000_000))
        meter = N.NetMeter(os.path.join(tmp, "m%d.db" % i))
        N.time.time = lambda: now
        for _ in range(r.choice([0, 30, 200])):
            meter._pending[int(now - r.random() ** 3 * 40 * 86400) // 300 * 300] = [r.randrange(9 ** 9), r.randrange(9 ** 8)]
        meter.flush(now)
        ids = [[r.choice([0, 1, 2, 3]), k, n] for k, n in enumerate(NAMES)]
        net = [[now - 4000 - r.random() ** 2 * 32 * 86400, r.randrange(0, 12), r.choice([6, 71, 53, 24]), r.randrange(0, 9 ** 8), r.randrange(0, 9 ** 9)] for _ in range(300)]
        u, mode, admin = N.NetUsage(meter), r.choice(["read", "read", "kept", "none", "error", "admin", "busy"]), r.random() < .7
        N.WinApi.is_admin = classmethod(lambda c: admin)
        # the program works with UTC days since 1899: the same rounding on both sides
        raw = [{"TimeStamp": struct.pack("<d", t / 86400 + 25569), "AppId": struct.pack("<i", a), "InterfaceLuid": (l << 48).to_bytes(8, "little"), "BytesSent": struct.pack("<q", x), "BytesRecvd": struct.pack("<q", y)} for t, a, l, x, y in net]
        net = [[N.NetUsage.ole_time(q["TimeStamp"])] + n[1:] for q, n in zip(raw, net)]
        if mode in ("read", "kept"):
            u.rows, u.newest = u.parse(raw, [{"IdType": bytes([k]), "IdIndex": struct.pack("<i", j), "IdBlob": n.encode("utf-16-le")} for k, j, n in ids])
            u.keep_today()
        if mode == "read":
            u.loaded = now
        else:
            u = N.NetUsage(meter)
        u.error, u.busy = {"error": "Broken", "admin": "admin"}.get(mode, ""), mode == "busy"
        b.net_usage = u
        asks, out = [], [u.pending(), u.partial()]
        for _ in range(8):
            d = N.NetUsage.day_start(now - r.randrange(0, 20) * 86400)
            q = [r.choice([1, 7, 15, 30, 4]), r.choice([None, d]), r.choice([-1, -1, r.randrange(24)]), r.randrange(-1, 4), r.random() < .5]
            b.settings["language"] = "fa" if q[4] else "en"
            lt = keep_local(now)
            asks.append(q)
            N_time = __import__("lmonitor.backend", fromlist=["x"]).time
            N_time.localtime = lambda t=None: keep_local(now if t is None else t)
            out.append(b.net_usage_view(*q[:4]))
        s.add("usage", {"meter": meter.path.replace("\\", "/"), "now": now, "net": net if mode == "read" else None, "ids": ids, "error": u.error, "busy": u.busy, "admin": admin, "asks": asks}, out)
    N.time.time = keep
    if "real" in sys.argv:
        u = N.NetUsage(N.NetMeter(os.path.join(tmp, "x.db")))
        u._load()
        s.add("real", 0, [len(u.rows), sum(d + p for _, _, d, p in u.rows), u.newest])
    return s.run(sys.argv[1], env={"APPDATA": tmp})


keep_local = time.localtime
if __name__ == "__main__":
    sys.exit(main())
