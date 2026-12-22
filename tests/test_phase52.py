"""v1.23 phase 1 - "Your PC": which parts this computer has (lmonitor/hardware/hardware_layout.py).

Only detected parts are drawn; an unknown value stays None (the page shows "-")."""
import os as _os, sys, json
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()

from lmonitor.hardware import hardware_layout as hl

# case type -> laptop / desktop
chk("notebook case (10) = laptop", hl.chassis_kind([10]) == "laptop")
for t in (8, 9, 14, 30, 31, 32):
    chk("portable case %d = laptop" % t, hl.chassis_kind([t]) == "laptop")
chk("tower (3) = desktop", hl.chassis_kind([3]) == "desktop")
chk("nothing known = unknown, not a desktop", hl.chassis_kind([]) == "unknown" and hl.chassis_kind(None) == "unknown")
chk("bad value does not crash", hl.chassis_kind(["x"]) == "unknown")
chk("battery + laptop GPU = laptop", hl.chassis_kind([3], True, "NVIDIA GeForce RTX 4060 Laptop GPU") == "laptop")
chk("UPS battery alone is not a laptop", hl.chassis_kind([3], True, "NVIDIA GeForce RTX 4070") == "desktop")

# drive bus / media type, as numbers (MSFT_PhysicalDisk) and as text (Get-PhysicalDisk)
chk("NVMe (17)", hl.drive_kind(17, 4) == "nvme" and hl.drive_kind("NVMe", "SSD") == "nvme")
chk("SATA SSD (11/4)", hl.drive_kind(11, 4) == "sata_ssd" and hl.drive_kind("SATA", "SSD") == "sata_ssd")
chk("SATA HDD (11/3)", hl.drive_kind(11, 3) == "hdd" and hl.drive_kind("SATA", "HDD") == "hdd")
chk("USB (7) is not inside", hl.drive_kind(7, 4) == "usb" and hl.drive_kind("USB", "Unspecified") == "usb")
chk("SATA, media unknown: not guessed (1.27.0); no spindle = SSD", hl.drive_kind("SATA", "Unspecified") == "other" and hl.drive_kind("SATA", "Unspecified", spindle=0) == "sata_ssd")
chk("unknown = other", hl.drive_kind("", "") == "other")

# CPU
chk("12700H: 6 P + 8 E", hl.core_split("12th Gen Intel(R) Core(TM) i7-12700H", 14, 20) == (6, 8))
chk("13900K: 8 P + 16 E", hl.core_split("13th Gen Intel(R) Core(TM) i9-13900K", 24, 32) == (8, 16))
chk("Ryzen: no split", hl.core_split("AMD Ryzen 7 7800X3D", 8, 16) is None)
chk("old Intel (2 threads each): no split", hl.core_split("Intel(R) Core(TM) i7-9700K", 8, 8) is None
    and hl.core_split("Intel(R) Core(TM) i7-10700K", 8, 16) is None)
chk("brand Core", hl.cpu_brand("12th Gen Intel(R) Core(TM) i7-12700H") == ("CORE", "i7-12700H"))
chk("brand Ryzen", hl.cpu_brand("AMD Ryzen 7 7800X3D 8-Core Processor") == ("RYZEN", "7 7800X3D"))

# graphics card shape table
specs = json.load(open(_os.path.join(ROOT, "lmonitor", "data", "gpu_specs.json"), encoding="utf-8"))
chk("spec table loads", len(specs["cards"]) > 20)
s = hl.gpu_spec("NVIDIA GeForce RTX 4070 Ti SUPER", specs)
chk("longest name wins (4070 Ti, not 4070)", s["known"] and s["fans"] == 3)
s = hl.gpu_spec("Some Future GPU 9999", specs)
chk("unknown card: neutral shape, marked unknown", not s["known"] and s["slots"] == 2)

# the whole layout from a recorded inventory (this laptop's), no sensors
class Info:
    gpu_drivers = [("NVIDIA GeForce RTX 4070 Laptop GPU", "1"), ("Intel(R) Iris(R) Xe Graphics", "2")]
    disks = [{"id": "0", "name": "WD PC SN560", "media": "SSD", "bus": "NVMe", "size": 1024209543168},
             {"id": "1", "name": "USB stick", "media": "Unspecified", "bus": "USB", "size": 32e9},
             {"id": "2", "name": "WD Blue", "media": "HDD", "bus": "SATA", "size": 2e12}]
    letter_disk = {"C": "0", "D": "0", "E": "2", "F": "1"}
    battery_wmi = (80000.0, 72000.0)
class Bat: percent = 80
inv = {"chassis": [10], "slots": [2], "cycles": [0],
       "cpu": [{"Name": "12th Gen Intel(R) Core(TM) i7-12700H", "NumberOfCores": 14, "NumberOfLogicalProcessors": 20}],
       "ram": [{"Capacity": 8589934592, "ConfiguredClockSpeed": 3200, "DeviceLocator": "Controller0-ChannelA-DIMM0",
                "FormFactor": 12, "SMBIOSMemoryType": 26, "Manufacturer": "Samsung"},
               {"Capacity": 8589934592, "ConfiguredClockSpeed": 3200, "DeviceLocator": "Controller1-ChannelA-DIMM0",
                "FormFactor": 12, "SMBIOSMemoryType": 26, "Manufacturer": "Samsung"}]}
L = hl.build(inv, Info(), None, None, Bat())
chk("laptop", L["kind"] == "laptop")
chk("2 SO-DIMM DDR4 8 GB 3200", len(L["ram"]["sticks"]) == 2 and L["ram"]["sticks"][0]["form"] == "SO-DIMM"
    and L["ram"]["sticks"][0]["type"] == "DDR4" and L["ram"]["sticks"][0]["gb"] == 8 and L["ram"]["sticks"][0]["speed"] == 3200)
chk("USB stick not drawn", [d["kind"] for d in L["drives"]] == ["nvme", "hdd"])
chk("drive letters", L["drives"][0]["letters"] == ["C:", "D:"] and L["drives"][1]["letters"] == ["E:"])
chk("discrete GPU from Windows' list", L["gpu"]["discrete"] and L["gpu"]["integrated"] == ["Intel Iris Xe Graphics"])
chk("laptop: no desktop card shape", L["gpu"]["spec"] is None)
chk("battery health from capacity", L["battery"]["health"] == 90 and L["battery"]["design_wh"] == 80.0)
chk("0 cycles = not reported (hidden)", L["battery"]["cycles"] is None)
chk("summary", L["summary"].startswith("Laptop · Core i7-12700H · RTX 4070 Laptop · 2 × 8 GB"))
L2 = hl.build({"chassis": [3], "ram": [], "cpu": []}, None, None, None, False)
chk("nothing known: desktop, no battery, no drives", L2["kind"] == "desktop" and L2["battery"] is None and L2["drives"] == [])
chk("single stick dict (PowerShell returns an object, not a list)",
    len(hl.build({"ram": inv["ram"][0]}, None, None, None, None)["ram"]["sticks"]) == 1)

# wiring
chk("backend detects once, in the background", "def hardware_layout(self)" in read("lmonitor", "backend.py")
    and 'name="hardware layout"' in read("lmonitor", "backend.py"))
br = read("lmonitor", "qt", "bridge.py")
chk("bridge property + poll stops when ready", "def hardwareLayout(self)" in br and "self._layout_timer.stop()" in br)
chk("spec table is in the build", r"lmonitor\data;lmonitor\data" in read("scripts", "build_app.bat"))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
