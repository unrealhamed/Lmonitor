"""parts.h against lmonitor/hardware (see same.py).   python native/window/compare_parts.py TEST_PARTS.exe"""
import json
import random
import struct
import sys
import types

from same import Same
import psutil
from lmonitor import engine
from lmonitor.engine import appinfo as AI
from lmonitor.hardware import battery_native as BN, disks_native as DN, hardware_layout as HL, hw_ident as HI, intro_info as II, partitions as PT
from lmonitor.qt import gpu_pick as GP

DRIVES = ["Samsung SSD 970 EVO Plus 1TB", "SAMSUNG MZVL2512HCJQ-00B00", "WDC WD10EZEX-08WN4A0", "WD Blue SN570 1TB", "KINGSTON SA400S37240G", "CT500MX500SSD4", "CT1000MX500SSD1", "ST2000DM008-2FR102", "MTFDDAV256TBN", "INTEL SSDPEKNW512G8", "HFS512GD9TNG", "SanDisk SDSSDA240G",
          "eMMC DF4064", "Micron 2300 NVMe", "KBG40ZNS256G", "Generic SSHD", "ST1000LX015 SSHD", "Some SSD", "", "WDS500G2B0B", "XPG GAMMIX S70", "PC SN810 NVMe WDC 512GB", "SK hynix PC711", "Crucial CT1000P3SSD8", "Virtual Disk", "Samsung SSD 860 EVO"]
GPUS = ["NVIDIA GeForce RTX 4070 Laptop GPU", "NVIDIA GeForce GTX 1060 6GB", "AMD Radeon(TM) Graphics", "AMD Radeon RX 6800 XT", "AMD Radeon(TM) RX Vega 10 Graphics", "Intel(R) UHD Graphics 770", "Intel(R) Arc(TM) A770 Graphics", "Intel(R) Iris(R) Xe Graphics", "AMD Radeon 780M Graphics", "AMD Radeon HD 8330",
        "Microsoft Basic Display Adapter", "Parsec Virtual Display Adapter", "Quadro P2000", "ATI Radeon HD 5700 Series", "AMD Radeon (TM) R9 200 Series", "Qualcomm(R) Adreno(TM) X1-85 GPU", "Some Card", "", "NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 3060 Ti", "NVIDIA GeForce RTX 5080"]
CPUS = ["12th Gen Intel(R) Core(TM) i7-12700H", "AMD Ryzen 7 5800H with Radeon Graphics", "Intel(R) Core(TM) Ultra 7 155H", "AMD Ryzen 5 3600 6-Core Processor", "Intel(R) Core(TM)2 Duo CPU E8400", "Snapdragon X Elite", ""]
MAKERS = ["ASUSTeK COMPUTER INC.", "LENOVO", "HP", "Dell Inc.", "To Be Filled By O.E.M.", "Micro-Star International Co., Ltd.", "Gigabyte Technology Co., Ltd.", "Acer", "System manufacturer", None, "Foo Bar Ltd", ""]
MODELS = ["FX507ZI4_FX507ZI", "ASUS TUF Gaming F15 FX507ZC4_FX507ZC4", "82JU", "Legion 5 15ACH6H", "OMEN by HP Laptop 16-b0xxx", "G5 5590", "System Product Name", "1.0", "X", None, "Nitro AN515-55", "TUF GAMING B550M-PLUS", "ROG STRIX Z690-I GAMING WIFI", "B450M DS3H", "Rev 1.0", "Dell G15 5511", "MS-7C02"]


def main():
    r, s = random.Random(46), Same()
    pick = lambda *a: r.choice(a)
    for n in DRIVES:
        for _ in range(60):
            a = [pick(None, "", "NVMe", "SATA", "ATA", "RAID", "SCSI", "USB", "SD", "Unknown", "Virtual", 17, 11, 8, 7, 1, "11", 99), pick(None, "", "SSD", "HDD", "3", 4, 0, "Unspecified"), n, pick("", "", "SCSI\\DISK&VEN_NVME&PROD_X", "USBSTOR\\DISK", "NVME\\X", "SD\\DISK"), pick(None, "", 0, 7200, "0", 4294967295, "x"), pick("", "", "2.5", "M.2", "mSATA", "3.5")]
            s.add("drive", a, HI.drive_kind(*a))
    table = HL.load_looks()
    subs = [i for row in table["looks"] for i in row.get("ids", [])] + [m + "0000" for m in table["makers"]]
    for n in GPUS + list(HL.load_specs()["cards"]):
        for _ in range(12):
            sub = r.choice(subs)
            pnp = pick("", "PCI\\VEN_10DE&DEV_2820", "PCI\\VEN_1002&DEV_1", "PCI\\VEN_8086&DEV_1", "PCI\\VEN_10DE&DEV_2684&SUBSYS_%s%s&REV_A1" % (sub[4:], sub[:4]))
            vid, mb, fans = pick(None, 0x10DE, 0x1002, 0x9999), pick(None, 0, 512, 8192), pick(None, 1, 2, 3, 4)
            c = HI.clean_gpu_name(n)
            v = HI.gpu_vendor(c, pnp, vid)
            spec = HL.gpu_spec(n)
            HL._reg = None
            II._reg, keep = (lambda p, names: {}), II._reg
            short = II.read(n)["gpu"]
            II._reg = keep
            s.add("gpu", [n, pnp, vid, mb, fans], [c, v, HI.gpu_class(c, v, mb), short, spec, HL.gpu_look(n, pnp, spec, fans)])
    raws = [HI._smbios_raw(), b"", b"\x27"]
    for w in (0, 650, 0x8000):
        raws.append(bytes([39, 0x10, 1, 0, 1, 1, 2, 3, 0, 0, 4, 0]) + struct.pack("<H", w) + b"\0\0" + b"Loc\0Name\0OEM\0Model 5\0\0" + bytes([1, 6, 1, 1, 0, 0, 0, 0]) + bytes([127, 4, 0, 0, 0, 0]))
    for x in raws:
        s.add("psus", x.hex(), HI.smbios_psus(x) if x else [])
    for _ in range(60):
        memo, rounds, ans = {}, [], []
        base = [["SuperIO", "NCT", "Fan", "Fan #1", 900], ["SuperIO", "NCT", "Fan", "Fan #2", 0], ["EmbeddedController", "EC", "Fan", "CPU Fan", 905], ["GpuNvidia", "RTX", "Fan", "GPU Fan 1", 1200], ["Psu", "P", "Fan", "Fan", 500], ["SuperIO", "NCT", "Voltage", "x", 1]]
        for _ in range(8):
            rows = [x[:4] + [pick(x[4], x[4] + r.uniform(-9, 9), 0, None) if r.random() < .3 else x[4]] for x in base]
            rounds.append(rows)
            ans.append(HI.fan_channels([tuple(x) for x in rows], memo))
        s.add("channels", rounds, json.loads(json.dumps(ans)))
    fam = [" ".join(m.get("all", []) + m.get("any", [])[:1]) for m in HL.load_chassis()["models"]["list"]]
    for i in fam + ["nothing known", ""]:
        for f in (None, 1, 2, 3, 4):
            s.add("shape", [i, f], HL.chassis("laptop", i, f))
    for m in MODELS + ["Z790 ITX", "B760I", "A620M-K", "MAG X670E TOMAHAWK", "PRIME B550M-A", "H610M-", None]:
        s.add("size", m or "", HL.board_size(m))
    for m in MAKERS:
        for a in MODELS:
            b = II.brand(m)
            f = r.choice(["ASUS TUF Gaming F15", "To be filled by O.E.M.", "", None, "Legion 5"])
            c = r.choice(CPUS)
            II._reg, keep = (lambda p, names: {"ProcessorNameString": c} if "Central" in p else {}), II._reg
            s.add("brand", [m, f, a, c], [b, II.family(f, a, b), II.read()["cpu"]])
            II._reg = keep
    for _ in range(100):
        rows = [{"d": pick(0, 1, "0", None), "n": r.randrange(1, 9), "l": pick("", "C", "D", "\0", "e", None), "s": pick(None, 0, 500 << 30), "t": pick("System", "Reserved", "Basic", "Recovery", "Strange", None), "sys": pick(True, False), "boot": pick(True, False), "lab": pick(None, "Win ", ""), "fs": pick(None, "NTFS", ""), "free": pick(None, 5, 10 << 30), "vs": pick(None, 400 << 30)} for _ in range(7)]
        got = []
        for p in PT.parse(rows).get("0", []):
            q = PT.live_free([dict(p, letter="")])[0]
            q["letter"] = p["letter"]
            got.append(q)
        s.add("partitions", rows, got)
    class I:
        pass
    for _ in range(80):
        a = [pick(0, 0x40000000), pick(0, 90000, 0xFFFFFFFF), pick(0, 70000, 0xFFFFFFFF), pick(5000, 0xFFFFFFFF), pick(0, 15999, 0xFFFFFFFF), pick(0, -20000, 45000, -0x80000000)]
        i, t = I(), I()
        i.caps, i.designed, i.full, t.capacity, t.voltage, t.rate = a
        s.add("battery", a, BN.words("B", i, t))
    # ---- whole PCs
    ns = types.ModuleType("pynvml")
    sys.modules["pynvml"] = ns
    for _ in range(900):
        rows = lambda *k: [{q: r.choice(v) for q, v in k} for _ in range(r.randrange(0, 5))]
        mem = {g.strip(): r.choice([0, 128, 4096, 8188]) for g in r.sample(GPUS, 6)}
        bat = r.random() < .6
        inv = {"ok": True, "chassis": pick([], [10], [3], [2], [31, 1], 10, None), "native": {"chassis": pick([], [10], [3]), "role": pick(None, 1, 2, 8), "lid": pick(None, True, False), "ups": r.random() < .1},
               "ram": rows(("Capacity", [None, 8 << 30, str(16 << 30), "x"]), ("ConfiguredClockSpeed", [None, 0, 4800]), ("Speed", [None, 5600]), ("DeviceLocator", ["DIMM 0", "", None, " A "]), ("BankLabel", ["BANK 0", "", None]), ("FormFactor", [8, 12, 0, 16]), ("SMBIOSMemoryType", [26, 34, 35, 30, 0]), ("Manufacturer", ["Samsung ", None])),
               "slots": pick([], [2], 4, [2, 2], None), "cycles": pick([], [0], [77], 312, None), "sys": pick([], [{"Manufacturer": r.choice(MAKERS), "Model": r.choice(MODELS), "SystemFamily": pick("ASUS TUF Gaming F15", "", None, "Legion 5"), "SystemSKUNumber": pick("", "SKU1", None), "PCSystemType": pick(None, 1, 2, 3)}]),
               "prod": pick([], [{"Name": r.choice(MODELS), "Version": pick("Legion 5 15ACH6H", "1.0", None, "System Version")}]), "board": pick([], {"Manufacturer": r.choice(MAKERS), "Product": r.choice(MODELS)}), "acpifans": pick(None, 0, 5, "3", "x")}
        if r.random() < .3:
            inv["cpu"] = [{"Name": r.choice(CPUS), "NumberOfCores": pick(None, 8), "NumberOfLogicalProcessors": pick(None, 16)}]
        info = I()
        info.gpu_adapters = [{"name": r.choice(GPUS), "pnp": pick("", "PCI\\VEN_10DE&DEV_1&SUBSYS_88881043", "PCI\\VEN_1002&DEV_1")} for _ in range(r.randrange(0, 4))]
        info.gpu_drivers = [[r.choice(GPUS), "1"] for _ in range(r.randrange(0, 3))]
        info.disks = [{"id": pick("0", "1", "2", 3), "name": r.choice(DRIVES), "bus": pick("NVMe", "SATA", "USB", "RAID"), "media": pick("SSD", "HDD", "", None), "size": pick(None, 512110190592, 2000398934016), "spindle": pick(None, 0, 7200), "form": pick("", "2.5", "M.2")} for _ in range(r.randrange(0, 5))]
        info.letter_disk = {L: pick("0", "1", "2") for L in r.sample("CDEFG", r.randrange(0, 5))}
        info.battery_wmi = pick(None, [90000, 71234], [0, 5], [56000, 57000])
        info.cpu_registry = r.choice(CPUS)
        host, gpu = I(), I()
        host.cpu_name_raw = pick("", r.choice(CPUS))
        ok, sg, nf = r.random() < .5, pick("", "geforce rtx 4070 laptop gpu", "RTX 3060"), pick(None, 0, 1, 2, 3)
        gpu.available, gpu.handle, gpu.display_name = ok, 0, lambda: sg
        ns.nvmlDeviceGetNumFans = lambda h: nf if nf is not None else 1 / 0
        asus = pick(None, None, ["CPU"], ["CPU", "GPU"], ["CPU", "GPU", "Middle"])
        psus = pick([], [{"maker": "X", "model": "", "name": "", "watts": 650}])
        GP.adapter_memory = lambda: mem
        engine.AsusFans.available = classmethod(lambda c: asus is not None)
        engine.AsusFans.fans = classmethod(lambda c: [(n, 0) for n in asus or []])
        HI.smbios_psus = lambda raw=None: psus
        keep = {k: getattr(info, k) for k in vars(info)}
        pc = {"cpu": host.cpu_name_raw, "sensor_gpu": sg, "gpu_ok": ok, "gpu_fans": nf, "battery": bat, "mem": mem, "asus": asus, "psus": psus, "cores": psutil.cpu_count(logical=False), "threads": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3)}
        q = json.loads(json.dumps([inv, keep, pc]))
        HL._cpu_registry = lambda: II_CPU
        s.add("build", q, HL.build(inv, info, host, gpu, bat))
    for _ in range(200):
        f = AI.SystemInfo(None, None)
        f.disks = [{"id": str(i), "name": r.choice(DRIVES), "bus": pick("NVMe", "SATA", "RAID"), "media": pick("SSD", ""), "size": 5, "spindle": pick(None, 0), "form": "", "pnp": "", "health": "", "state": ""} for i in range(r.randrange(1, 4))]
        ds = json.loads(json.dumps(f.disks))
        o = {"video": pick([], {"Name": "A", "DriverVersion": None, "PNPDeviceID": "X"}, [{"Name": None}, {"Name": "B", "DriverVersion": "1.2"}]), "dd": [{"Index": i, "PNPDeviceID": pick(None, "SCSI\\DISK&VEN_NVME&P")} for i in range(3)], "bdes": pick([], [None, 90000], 5), "bful": pick([], [80000], None)}
        got = [{"DeviceId": pick(0, "1", 2), "FriendlyName": pick(None, "Q"), "Model": "M", "Media": pick("SSD", "Unspecified", None), "Bus": "x", "Health": "Healthy", "State": pick(None, "OK"), "Size": 1, "SpindleSpeed": pick(None, 0, 7200), "Wear": pick(None, 3)} for _ in range(2)]
        got = [g for i, g in enumerate(got) if str(g["DeviceId"]) not in [str(x["DeviceId"]) for x in got[:i]]]
        f._apply_wmi(o)
        f._kept, f._keep, f._json_t = (lambda *a: None), (lambda *a: None), (lambda *a: got)
        f._physical_disks()
        s.add("facts", [ds, o, got], [f.disks, f.gpu_drivers, f.gpu_adapters, f.battery_wmi, [f.disk_kind(d) for d in f.disks]])
    f = AI.SystemInfo(None, None)
    f._windows()
    N = AI.WhatsNew
    s.add("windows", 0, [f.windows, N.pending("1.40.0", "1.46.0"), N.pending("1.46.0", "1.46.0"), N.latest("1.44.0"), N.tour()])
    engine.WinApi.setup()
    n = HL.native_signals()
    s.add("now", 0, [DN.read(), REAL_MEM, [x[:4] for x in BN.rows()], n, psutil.cpu_count(logical=False), psutil.cpu_count(), len(engine.StorageReader().read()), engine.WinApi.is_admin(), II_CPU])
    return s.run(sys.argv[1])


II_CPU = str(II._reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", ("ProcessorNameString",)).get("ProcessorNameString") or "").replace("(R)", "").replace("(TM)", "")
REAL_MEM = GP.adapter_memory()
if __name__ == "__main__":
    sys.exit(main())
