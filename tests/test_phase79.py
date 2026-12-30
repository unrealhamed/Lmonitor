"""v1.40.4 - drives from the storage drivers (no drive was shown when Get-PhysicalDisk did not answer
within 12 s on slower PCs); one PowerShell for the rest of the system info; no Win32_Processor."""
import os as _os, sys, struct, time, tempfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
import lmonitor.engine as E
from lmonitor.hardware import disks_native as DN, hardware_layout as H, hw_ident
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
tmp = tempfile.mkdtemp(prefix="lm79_")
E.Paths.CFG_DIR = tmp
E.Paths.LOG_FILE = _os.path.join(tmp, "error.log")

# ---- the driver structures
def device(bus, vendor, product):
    head = bytearray(40)
    struct.pack_into("<II", head, 0, 1, 0)
    vo = 40; po = vo + len(vendor) + 1
    struct.pack_into("<II", head, 12, vo if vendor else 0, po)
    struct.pack_into("<I", head, 28, bus)
    return bytes(head) + vendor.encode() + b"\0" + product.encode() + b"\0"
chk("NVMe bus and name", DN.parse_device(device(17, "", "WD PC SN560 SDDPNQE-1T00-1002"))[:2] == ("NVMe", "WD PC SN560 SDDPNQE-1T00-1002"))
chk("ATA vendor left out", DN.parse_device(device(11, "ATA", "ST1000LM035-1RK172"))[:2] == ("SATA", "ST1000LM035-1RK172"))
chk("vendor put before the product", DN.parse_device(device(11, "HGST", "HTS721010A9E630"))[1] == "HGST HTS721010A9E630")
chk("short answer -> None", DN.parse_device(b"\0" * 8) is None)
chk("seek penalty: spinning", DN.parse_seek_penalty(struct.pack("<II?", 12, 12, True)) is True)
chk("seek penalty: solid", DN.parse_seek_penalty(struct.pack("<II?", 12, 12, False)) is False)
chk("seek penalty unknown", DN.parse_seek_penalty(None) is None)
chk("size from DISK_GEOMETRY_EX", DN.parse_size(bytes(24) + struct.pack("<q", 1000204886016)) == 1000204886016)
# their kinds, as the drawing and Hardware name them
chk("HDD from the seek penalty", hw_ident.drive_kind("SATA", "HDD", "ST1000LM035-1RK172") == "hdd")
chk("SATA SSD from the seek penalty", hw_ident.drive_kind("SATA", "SSD", "SanDisk SDSSDA240G") == "sata_ssd")
chk("NVMe from the bus", hw_ident.drive_kind("NVMe", "SSD", "WD PC SN560") == "nvme")

# ---- SystemInfo: the drives are there before "ready", whatever PowerShell does
calls = []
def slow_ps(script, timeout=12):
    calls.append(script)
    raise __import__("subprocess").TimeoutExpired("powershell", timeout)
real_read, real_ps = DN.read, E.SystemInfo._powershell
DN.read = lambda: ([{"id": "0", "name": "ST1000LM035-1RK172", "bus": "SATA", "media": "HDD", "size": 1e12, "spindle": None,
                     "pnp": "", "health": "", "state": ""}], {"C": "0"})
E.SystemInfo._powershell = staticmethod(slow_ps)
class G: available = False
si = E.SystemInfo(None, G()); si._collect()
chk("PowerShell timing out: the drive is still there", [d["name"] for d in si.disks] == ["ST1000LM035-1RK172"])
chk("... with its letter", si.letter_disk == {"C": "0"})
chk("... and ready", si.ready)
chk("one PowerShell for video / paths / battery (+ the health)", sum("Win32_VideoController" in c for c in calls) == 1 and
    all("Win32_VideoController" not in c or "Win32_DiskDrive" in c for c in calls))
chk("disk_kind on Hardware: HDD", E.SystemInfo.disk_kind(si.disks[0]) == "HDD")
# the health is added from Get-PhysicalDisk, by drive number
si2 = E.SystemInfo(None, G())
si2.disks = [dict(DN.read()[0][0])]
si2._json_t = lambda s, t: [{"DeviceId": 0, "FriendlyName": "x", "Media": "HDD", "Bus": "SATA", "Health": "Warning",
                             "State": "OK", "Size": 1, "SpindleSpeed": 5400}]
si2._physical_disks()
chk("health merged by drive number", si2.disks[0]["health"] == "Warning" and si2.disks[0]["name"] == "ST1000LM035-1RK172")
# when the drivers gave nothing, Get-PhysicalDisk gives the drives (as before)
si3 = E.SystemInfo(None, G())
si3._json_t = lambda s, t: ([{"DriveLetter": "C", "DiskNumber": 1}] if "Get-Partition" in s else
                            [{"DeviceId": 1, "FriendlyName": "Samsung SSD 860", "Media": "SSD", "Bus": "SATA",
                              "Health": "Healthy", "State": "OK", "Size": 5e11, "SpindleSpeed": 0}])
si3._physical_disks()
chk("fallback: drives and letters from Get-PhysicalDisk", si3.disks[0]["name"] == "Samsung SSD 860" and si3.letter_disk == {"C": "1"})
# the answer of the one PowerShell
si4 = E.SystemInfo(None, G()); si4.disks = [{"id": "0", "pnp": ""}]
si4._apply_wmi({"video": {"Name": "AMD Radeon R7 M265", "DriverVersion": "1", "PNPDeviceID": "PCI\\VEN_1002"},
                "dd": [{"Index": 0, "PNPDeviceID": "SCSI\\DISK&VEN_NVME&PROD_X"}], "bdes": [41000], "bful": 38000})
chk("video, drive path and battery from one answer", si4.gpu_adapters[0]["name"] == "AMD Radeon R7 M265" and
    si4.disks[0]["pnp"].startswith("SCSI") and si4.battery_wmi == (41000.0, 38000.0))
DN.read, E.SystemInfo._powershell = real_read, real_ps

# ---- the layout gets the drives
L = H.build({"chassis": [10], "sys": {"Manufacturer": "Acme", "Model": "Book"}}, si, battery=True)
chk("drawing gets the HDD", [d["kind"] for d in L["drives"]] == ["hdd"] and L["drives"][0]["letters"] == ["C:"])
chk("no Win32_Processor in the inventory", "Win32_Processor" not in H.SCRIPT)
chk("CPU name without WMI", bool(H.build({}, None)["cpu"]["name"]) or _os.name != "nt")
if _os.name == "nt":
    t = time.perf_counter(); d, l = real_read()
    chk("real drivers answer fast (%d ms)" % ((time.perf_counter() - t) * 1000), time.perf_counter() - t < 2)

# ---- 1.40.4: a laptop that is not in the list says its exact model, with a Copy button
M = H.model_label
chk("HP: maker, model, board", M("HP", "Victus by HP Laptop 16-d0xxx", "", "103C_5335KV HP Victus", "88F8") == "HP · Victus by HP Laptop 16-d0xxx (board 88F8)")
chk("Lenovo: the number and the name", M("LENOVO", "82JU", "Legion 5 15ACH6H", "", "LNVNB161216") == "LENOVO · 82JU · Legion 5 15ACH6H (board LNVNB161216)")
chk("a version number is not a name", M("ASUSTeK COMPUTER INC.", "X540LJ", "1.0", "X", "X540LJ") == "ASUSTeK COMPUTER INC. · X540LJ")
chk("Acer V2.15 left out", M("Acer", "Aspire E1-572G", "V2.15", "", "") == "Acer · Aspire E1-572G")
chk("firmware placeholders left out", M("To be filled by O.E.M.", "To be filled by O.E.M.", "", "", "") == "")
chk("the layout carries the label", "label" in L["system"])
ls = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "yourpc", "LaptopScene.qml"), encoding="utf-8").read()
fa = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
br = open(_os.path.join(ROOT, "lmonitor", "qt", "bridge.py"), encoding="utf-8").read()
chk("the model line only on the plain drawing", "visible: sc.neutral && !!sc.modelLabel" in ls and 'Tr.t("Model: ")' in ls)
chk("Copy puts it on the clipboard", "backend.copyText(sc.modelLabel)" in ls and "def copyText(self, text):" in br and "clipboard().setText" in br)
chk("Persian texts", all(('"%s":' % k) in fa for k in ("Model: ", "Copy", "Copied")))


# ---- 1.40.4: the engine as one package by subject; the window can be driven from a file only from source
import glob as _g
parts = sorted(_os.path.basename(p) for p in _g.glob(_os.path.join(ROOT, "lmonitor", "engine", "*.py")))
# 1.41.0: + coolingtest.py, 1.41.1: + coolingsmart.py, 1.42.0: + gameoptions.py, hotkey.py, watch.py, 1.43.0: + overlaywatch.py, coolingview.py, 1.44.0: + coolingmarks.py, 1.45.0: + coresessions.py, qr.py
chk("engine split into parts", len(parts) == 24 and not _os.path.exists(_os.path.join(ROOT, "lmonitor", "engine.py")))
chk("every part is loaded and exported", len(E._PARTS) == 21 and all(hasattr(E, n) for n in ("SystemInfo", "Telemetry", "FpsMonitor", "WhatsNew", "Paths")))
chk("the project folder is still found", _os.path.exists(_os.path.join(E.Paths.HERE, "lmonitor", "engine", "__init__.py")))
app_src = open(_os.path.join(ROOT, "lmonitor", "qt", "app.py"), encoding="utf-8").read()
chk("file control only from source, without admin", 'if ctl and "--no-admin" in sys.argv and not getattr(sys, "frozen", False):' in app_src)


# ---- 1.40.4: cooling over time - the same power and load from ANY game, first week against now (1.41.0: a week, was a month)
CT = E.CoolingTrend
D = 86400.0
now = 1.8e9
def sm(day, game, gt, gp, ct=70, cp=45, dur=1800, gu=95):
    return {"game": game, "start": now - (100 - day) * D, "duration": dur, "g_temp": [gt, gt + 5], "g_use": [gu, 99],
            "g_pow": [gp, gp + 10], "c_temp": [ct, ct + 8], "c_use": [40, 80], "c_pow": [cp, cp + 10]}
# first week: two heavy games at ~115 W, a light one at 60 W
early = [sm(d, "cyberpunk2077.exe", 74, 115) for d in (1, 3.5, 6)] + [sm(d, "rdr2.exe", 75, 112) for d in (2, 7)] \
        + [sm(d, "valorant.exe", 60, 60, gu=70) for d in (1.5, 4, 5)]
chk("a short session is not a point", CT.point(sm(1, "x", 70, 100, dur=300)) is None)
chk("an idle graphics card is left out", CT.point(sm(1, "x", 50, 20, gu=10))["g"] is None)
ct = CT(_os.path.join(tmp, "cooling.json"))
chk("not enough history: learning", ct.update(early, now=now - 93 * D)["gpu"]["status"] == "learning")
# months later: OTHER games (never played in the first week) at the same power, about as warm
same = [sm(d, "eldenring.exe", 75, 114) for d in (94, 95.5)] + [sm(d, "witcher3.exe", 74, 117) for d in (97, 98.5)]
st = ct.update(early + same, now=now)
chk("other games at the same power, same temperature: as before", st["gpu"]["status"] == "same" and st["gpu"]["matched"] == 4 and st["gpu"]["games"] == 2)
ct2 = CT(_os.path.join(tmp, "cooling2.json"))
hot = [sm(d, "eldenring.exe", 83, 113) for d in (94, 95.5)] + [sm(d, "witcher3.exe", 84, 116) for d in (97, 98.5)] + [sm(99, "valorant.exe", 68, 61, gu=72)]
st2 = ct2.update(early + hot, now=now)
chk("other games, same power, ~8-9° hotter: warmer", st2["gpu"]["status"] == "warmer" and 7.5 <= st2["gpu"]["diff"] <= 9.5 and st2["gpu"]["games"] == 3)
ins = CT.insight(st2)
chk("Home suggests cleaning the fans", ins and "graphics card now gets about" in ins["text"] and "first week" in ins["text"] and ins["go"] == "Cooling test")
ct3 = CT(_os.path.join(tmp, "cooling3.json"))
heavier = [sm(d, "eldenring.exe", 86, 160) for d in (94, 95.5, 97, 98.5)]  # much more power: no twin in the first week
chk("a heavier load is not 'hotter': no twins, still learning", ct3.update(early + heavier, now=now)["gpu"]["status"] == "learning")
ct4 = CT(_os.path.join(tmp, "cooling4.json"))
one = [sm(d, "eldenring.exe", 85, 114) for d in (95, 98)]                    # one hot game twice is not enough
chk("one game alone does not decide", ct4.update(early + one, now=now)["gpu"]["status"] == "learning")
chk("points are kept apart from the 200 sessions", len(ct2.load()) == 13 and ct2.update(early + hot, now=now)["points"] == 13)
hp = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", "HardwarePage.qml"), encoding="utf-8").read()
be = open(_os.path.join(ROOT, "lmonitor", "backend.py"), encoding="utf-8").read()
chk("its own page shows it (1.42.0, not Hardware any more), Home gets the insight", "coolG" not in hp and "CoolingNow {" in open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", "CoolingTestPage.qml"), encoding="utf-8").read() and '"cooling": self._cooling' in be and "CoolingTrend.insight(self._cooling)" in be)
chk("Persian: cooling texts and the insight pattern", all(('"%s":' % k) in fa for k in ("PC cooling", "Hotter than in its first week", "As before"))
    and "hotter than in its first week\\.$/" in fa)
# ---- 1.40.4: ask for a drawing (a GitHub issue the person sends)
chk("request button + slot", "backend.requestMap()" in ls and "def requestMap(self):" in br and "issues/new?title=" in br and '"Ask for this drawing":' in fa)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
