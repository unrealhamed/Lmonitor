"""live.h against telemetry.py, overlaysample.py, graphs.py and backend.py (see same.py).   python native/window/compare_live.py TEST_LIVE.exe"""
import random
import sys
from types import SimpleNamespace as NS

from same import Same
from lmonitor import backend as K
from lmonitor.engine import AppInfo, Hud, Metrics, Missing, OverlayPresets, OverlaySample, Settings, telemetry as T, winapi
from lmonitor.graphs import GraphHistory

winapi.WinApi.setup()
GB = 1024 ** 3


def snap(r):
    n = lambda lo, hi: None if r.random() < .15 else r.choice([r.uniform(lo, hi), float(r.randrange(lo, hi)), r.randrange(lo, hi), r.randrange(lo, hi) + .5])
    tot = r.choice([8, 12, 16, 24])
    return {"g_use": n(0, 100), "g_temp": n(30, 95), "g_pow": n(5, 200), "g_clk": n(200, 2800), "g_mem": None if r.random() < .2 else [r.uniform(0, tot), tot - r.random() / 9], "g_fan": n(0, 100), "g_hot": n(35, 110), "c_use": n(0, 100), "c_temp": n(30, 100), "c_pow": n(5, 120), "c_clk": n(800, 5200),
            "c_approx": r.random() < .3, "vm": {"percent": round(r.uniform(5, 99), 1), "used": r.randrange(GB, 30 * GB), "total": 32 * GB - 1234567, "available": r.randrange(GB, 30 * GB)}, "sw": {"percent": round(r.uniform(0, 99), 1), "used": r.randrange(0, 9 * GB), "total": r.choice([0, 16 * GB])}, "net_down": n(0, 9 ** 8), "net_up": n(0, 9 ** 6)}


def objs(s):
    return dict(s, vm=NS(**s["vm"]), sw=NS(**s["sw"]))


def main():
    r, s = random.Random(5), Same()
    names = ["nvidia geforce rtx 3060 laptop gpu", "", "AMD Radeon(TM) Graphics", "Intel(R) Core(TM) i7-12700H CPU @ 2.30GHz", "amd ryzen 7 5800x3d 8-core processor", "Intel(R) Arc(TM) A770 Graphics", "nvidia geforce rtx 4070 ti super", "GPU", "CPU Fan", "Fan #2", "GPU fan 2", "fan", "Pump-Fan : 1", "some very long name of a graphics card nobody has"]
    for n in names:
        s.add("pretty", n, [T.pretty_name(n), T.OverlayModel.fan_label(n)])
    b = K.Backend.__new__(K.Backend)
    st = Settings()
    st.data = Settings._clean(dict(Settings.DEFAULTS))
    b.settings = st
    b.fps = NS(alive=True)
    b.telemetry = NS(snap={}, interval=1.0, info=NS(cpu_registry=""))
    b.host = NS(cpu_name_raw="Intel Core i7")
    b.gpu = NS(vendor=lambda: "nvidia", display_name=lambda: "nvidia geforce", stale=False)
    b.overlay_model = om = T.OverlayModel(st, None, None, None, None)
    for _ in range(400):
        x = snap(r)
        st.data["net_unit"] = r.choice(["bits", "bytes"])
        s.add("snap", [x, st.data["net_unit"] == "bits"], om.from_snap(objs(x)))
        for k, (t, _c) in om.from_snap(objs(x)).items():
            s.add("dash", [k, t], [b.overlay_dash(t), b.overlay_parts(k, t)])
    for k, t in (("fps", "N/A"), ("avg", "Avg N/A"), ("low", "1%Low --"), ("ft", "-- ms"), ("fans", "CPU -- · GPU 2700 rpm"), ("fans", "N/A"), ("low", "1%Low 118"), ("x", "↓ 1.2MB/s")):
        s.add("dash", [k, t], [b.overlay_dash(t), b.overlay_parts(k, t)])
    for i in range(250):
        d = dict(Settings.DEFAULTS, net_unit=r.choice(["bits", "bytes"]), ov_preset=r.choice(["minimal", "custom", "card", "graph"]), ov_design=r.choice(["bar", "card"]), hud_window=r.choice(Hud.WINDOWS), hud_theme=r.choice(Hud.THEMES)[0], show={k: r.random() < .5 for k in Metrics.KEYS},
                 ov_custom=r.choice([{}, {k: r.random() < .5 for k in Metrics.KEYS}]), hud_items=r.sample(Hud.ORDER, r.randrange(1, len(Hud.ORDER))), order={"groups": r.sample([g for g, _ in Metrics.GROUPS], len(Metrics.GROUPS)), "items": {}})
        st.data = Settings._clean(d)
        full = r.choice([3000, 4500, 6000])
        b.fan_full = lambda: full
        s.add("samples", [st.data, b.group_colors(), full], [b.sample_bars(), b.sample_huds()[0]])
    for _ in range(60):
        h, t, rows = GraphHistory(b.HUD_KEYS, 330), 1.79e9 + r.random() * 1000, []
        for _ in range(r.randrange(0, 500)):
            t += r.choice([.125, .25, .25, .26, 1, 1, 1.4, 3, 7 if r.random() < .1 else .25, 40 if r.random() < .05 else 1])
            q = {k: v for k, v in snap(r).items() if k in b.HUD_KEYS}
            if r.random() < .3:
                q = {k: None for k in q}
            f = r.choice([None, {"CPU fan": 2400.0 + r.random(), "GPU fan": 2000.0}, {"CPU fan": None}])
            rows.append([t, q, f])
            h.add(q, f, t)
        b.hud_hist, b.telemetry.interval, slow = h, r.choice([1.0, 2.0, 5.0]), r.choice([1.1, 2.4])
        per = r.choice([.25, .125, 1.0])
        b.hud_period, b.slow_late, b._hud_live, b._now_numbers = (lambda: per), (lambda: slow), {}, lambda live: 0
        K.time = NS(**{**vars(__import__("time")), "time": lambda: 5.0})
        b.fan_full = lambda: 6000
        out = [b.graph_series(q) for q in (0, 60, 300)] + [b.live_view()]
        out[3].pop("now")
        s.add("graph", [rows, b.telemetry.interval, per, slow], out)
    for _ in range(300):
        x = snap(r)
        ch = lambda *a: r.choice(a)
        disks = [{"id": str(i), "name": ch("Samsung SSD 980 PRO 1TB", "WD Blue", "KINGSTON SNV2S1000G with a very long name", ""), "health": ch("Healthy", "Warning", "Unhealthy", ""), "state": ch("OK", "Unknown", "Degraded", ""), "media": ch("SSD", "HDD", ""), "bus": ch("NVMe", "SATA", "USB"), "pnp": "", "spindle": None, "form": ""} for i in range(r.randrange(0, 8))]
        sens = [[ch("Storage", "Motherboard", "SuperIO", "Battery", "GpuNvidia", "Cooler"), ch("Samsung SSD 980 PRO 1TB", "WD Blue", "Nuvoton NCT6798D"), ch("Temperature", "Fan", "Voltage", "Level", "Data"), ch("Temperature #1", "Percentage Used", "Remaining Life", "CPU Fan", "Vcore", "Degradation Level", "Data Written"), r.uniform(0, 100)] for _ in range(r.randrange(0, 20))]
        info = {"windows": ch("", "Windows 11 Pro 24H2"), "cpu_registry": ch("", "AMD Ryzen 5 5600"), "gpu_drivers": ch([], [["AMD Radeon RX 6600", "31.0"]], [["NVIDIA GeForce RTX 3060 Laptop GPU", ""], ["Intel(R) UHD", "3.1"]]), "battery_wmi": ch(None, [90000, 71234]), "disks": disks, "letter_disk": {"C": "0", "D": "1"}, "nvidia": ch("", "572.1"), "ready": r.random() < .5}
        items = [["Wi-Fi", 866, 1234.5, 99.0, True, "Wi-Fi"], ["Ethernet", 0, 5e6, 2048, False, ""], ["VPN with a very long name that nobody ever wants to read", 100, None, None, False, ""]][r.randrange(0, 3):r.randrange(1, 4)]
        f = {"snap": x, "cpu_name": ch("", "Intel Core i7-12700H"), "gpu_name": ch("", "nvidia geforce rtx 3060 laptop gpu"), "vendor": ch("nvidia", "amd", "other"), "gpu_type": ch("", "GpuIntel"), "info": info, "admin": r.random() < .5, "driver": r.random() < .5, "loading": r.random() < .5, "cpu_ok": r.random() < .5, "cpu_stale": r.random() < .2, "gpu_stale": r.random() < .2, "cores": 14, "threads": 20,
             "drives": [{"mount": "C:\\", "fs": "NTFS", "label": ch("", "Windows"), "total": 10 ** 12, "used": 3 * 10 ** 11, "free": 7 * 10 ** 11, "pct": 30.1}, {"mount": "E:\\", "fs": "FAT32", "label": "x", "total": 10 ** 9, "used": 1000, "free": 10 ** 9, "pct": .1}][:r.randrange(0, 3)], "sensors": sens, "battery": ch(None, {"percent": ch(255, 80, 100), "plugged": r.random() < .5, "secs": ch(-1, -2, 8000)}),
             "net": {"total": [ch(None, 5000), 7.0], "items": items}, "fans": ch([], [["CPU fan", 2400], ["GPU fan", None]]), "board": ch("", "ASUS TUF")}
        tel = T.Telemetry.__new__(T.Telemetry)
        tel.snap = objs(x)
        host = NS(cpu_name_raw=f["cpu_name"], gpu_type=f["gpu_type"], loading=f["loading"], board_name=f["board"], enable_extras=lambda *a: 0)
        tel.host, tel.cpu, tel.gpu = host, NS(stale=f["cpu_stale"], available=f["cpu_ok"]), NS(stale=f["gpu_stale"], vendor=lambda: f["vendor"], display_name=lambda: f["gpu_name"])
        I = T.SystemInfo.__new__(T.SystemInfo)
        I.__dict__.update({k: v for k, v in info.items() if k != "nvidia"}, nvidia_driver=info["nvidia"])
        tel.info, tel.storage, tel.sensors = I, NS(read=lambda: f["drives"]), NS(read=lambda: [tuple(q) for q in sens])
        bt = f["battery"]
        tel.battery = NS(read=lambda: None if bt is None else NS(percent=bt["percent"], power_plugged=bt["plugged"], secsleft=bt["secs"]))
        tel.network = NS(total=lambda: f["net"]["total"], interfaces=lambda: [q[:4] for q in items], virtual={q[0] for q in items if not q[4]})
        tel.driver_ok, tel.is_admin, tel.fan_source = (lambda: f["driver"]), (lambda: f["admin"]), (lambda: f["fans"])
        T.psutil = NS(cpu_count=lambda logical=True: 20 if logical else 14)
        b.telemetry = tel
        cols = [b.hardware_sections(i) for i in range(6)]
        for col in cols[5]:
            for sec in col:
                sec["rows"] = [q for q in sec["rows"] if q["a"] != "Python"]
        s.add("rows", f, cols)
    for i in range(300):
        f = {k: r.random() < .5 for k in ("loading", "safe", "admin", "lib", "stale", "fps_alive", "game")}
        f.update(driver=r.choice([True, False, None]), fps_file=r.random() < .7, gpu_vendor=r.choice(["nvidia", "amd"]))
        out = []
        for k in ("cpu", "fan", "gpu", "fps"):
            y = Missing.why(k, f)
            out += [y, Missing.state(k, y, False), Missing.state(k, y, True)]
        s.add("why", f, out)
    return s.run(sys.argv[1])


if __name__ == "__main__":
    assert AppInfo.VERSION == "1.46.0" and OverlaySample and OverlayPresets
    sys.exit(main())
