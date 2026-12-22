"""v1.27.0 (round 3) - hardware identification for old and new parts (lmonitor/hardware/hw_ident.py):
drives from bus + device path + media + spindle + name, graphics cards from the PCI vendor and
each generation's integrated parts, fans only from sources that name real fans."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
from lmonitor.hardware import hw_ident as H

# ---- drives
D = [  # (bus, media, model, pnp, spindle) -> kind
    ("NVMe", "SSD", "WD PC SN560 SDDPNQE-1T00-1002", r"SCSI\DISK&VEN_NVME&PROD_WD_PC_SN560", 0, "nvme"),
    ("17", "4", "Samsung SSD 970 EVO 500GB", "", 0, "nvme"),
    ("RAID", "Unspecified", "INTEL SSDPEKNW512G8", r"SCSI\DISK&VEN_NVME&PROD_INTEL_SSDPEKNW51", None, "nvme"),   # Intel RST
    ("RAID", "SSD", "SAMSUNG MZVLB512HAJQ-00000", "", 0, "nvme"),          # RST, no VEN_NVME
    ("SCSI", "Unspecified", "Samsung SSD 950 PRO 256GB", r"SCSI\DISK&VEN_SAMSUNG&PROD_SSD_950_PRO", None, "nvme"),  # Samsung NVMe driver
    ("SCSI", "0", "TOSHIBA KXG50ZNV256G", "", None, "nvme"),
    ("RAID", "0", "SK hynix BC501 HFM256GDJTNG-8310A", "", None, "nvme"),
    ("RAID", "0", "CT500P1SSD8", "", None, "nvme"),
    ("SATA", "SSD", "Samsung SSD 860 EVO 500GB", "", 0, "sata_ssd"),
    ("11", "0", "KINGSTON SA400S37240G", "", 0, "sata_ssd"),               # unspecified media, no spindle
    ("SATA", "Unspecified", "ST1000LM035-1RK172", "", 5400, "hdd"),
    ("SATA", "HDD", "WDC WD10EZEX-08WN4A0", "", 7200, "hdd"),
    ("ATA", "Unspecified", "Hitachi HTS545050A7E380", "", None, "other"),  # nothing says: not guessed
    ("MMC", "Unspecified", "BJTD4R", "", None, "emmc"),                    # cheap laptop eMMC
    ("SD", "0", "SD64G", "", None, "emmc"),
    ("USB", "Unspecified", "SanDisk Ultra USB 3.0", r"USBSTOR\DISK&VEN_SANDISK", None, "usb"),
    ("File Backed Virtual", "Unspecified", "Msft Virtual Disk", "", None, "virtual"),
]
for bus, media, model, pnp, sp, want in D:
    got = H.drive_kind(bus, media, model, pnp, sp)
    chk("drive %-34s -> %s" % (model[:34], want), got == want)

# ---- graphics
G = [  # (name, pnp) -> (vendor, class)
    ("NVIDIA GeForce RTX 4070 Laptop GPU", r"PCI\VEN_10DE&DEV_2860", "nvidia", "discrete"),
    ("NVIDIA GeForce GT 730", "", "nvidia", "discrete"),
    ("NVIDIA GeForce 9600 GT", "", "nvidia", "discrete"),
    ("NVIDIA GeForce GTX 960M", "", "nvidia", "discrete"),
    ("NVIDIA Quadro K2000", "", "nvidia", "discrete"),
    ("NVS 310", r"PCI\VEN_10DE&DEV_107D", "nvidia", "discrete"),
    ("AMD Radeon HD 7850", "", "amd", "discrete"),
    ("AMD Radeon R9 200 Series", "", "amd", "discrete"),
    ("Radeon (TM) RX 480 Graphics", "", "amd", "discrete"),
    ("AMD Radeon(TM) R7 Graphics", "", "amd", "integrated"),              # A10 APU
    ("AMD Radeon HD 7660D", "", "amd", "integrated"),                     # Trinity APU
    ("AMD Radeon HD 6520G", "", "amd", "integrated"),
    ("AMD Radeon(TM) Vega 8 Graphics", "", "amd", "integrated"),
    ("AMD Radeon(TM) Graphics", r"PCI\VEN_1002&DEV_1638", "amd", "integrated"),
    ("AMD Radeon 780M Graphics", "", "amd", "integrated"),
    ("AMD Radeon RX 6600M", "", "amd", "discrete"),
    ("AMD Radeon RX Vega 56", "", "amd", "discrete"),
    ("AMD FirePro W5100", "", "amd", "discrete"),
    ("ATI Radeon HD 5770", "", "amd", "discrete"),
    ("Intel(R) HD Graphics 4000", "", "intel", "integrated"),
    ("Intel(R) UHD Graphics 620", r"PCI\VEN_8086&DEV_5917", "intel", "integrated"),
    ("Intel(R) Iris(R) Xe Graphics", "", "intel", "integrated"),
    ("Intel(R) Arc(TM) Graphics", "", "intel", "integrated"),             # Meteor Lake iGPU
    ("Intel(R) Arc(TM) A770 Graphics", "", "intel", "discrete"),
    ("Intel(R) Arc(TM) B580 Graphics", "", "intel", "discrete"),
    ("Mobile Intel(R) 4 Series Express Chipset Family", "", "intel", "integrated"),
    ("Microsoft Basic Display Adapter", r"PCI\VEN_1414", "microsoft", "virtual"),
    ("Parsec Virtual Display Adapter", "", "", "virtual"),
    ("ASPEED Graphics Family", r"PCI\VEN_1A03&DEV_2000", "aspeed", "integrated"),
]
for name, pnp, vend, cls in G:
    v = H.gpu_vendor(name, pnp)
    chk("gpu %-40s -> %s %s" % (name[:40], vend, cls), v == vend and H.gpu_class(name, v) == cls)

m, rest = H.pick_gpu([{"name": "Intel(R) HD Graphics 4600", "pnp": r"PCI\VEN_8086&DEV_0416"},
                      {"name": "AMD Radeon HD 8970M", "pnp": r"PCI\VEN_1002&DEV_6801"}])
chk("old laptop: the AMD card, not the first-listed Intel one", m["name"] == "AMD Radeon HD 8970M" and m["cls"] == "discrete" and len(rest) == 1)
m, rest = H.pick_gpu([{"name": "Parsec Virtual Display Adapter"}, {"name": "AMD Radeon(TM) Vega 8 Graphics"}])
chk("APU only: the integrated one, virtual adapters left out", m["cls"] == "integrated" and rest == [])
chk("no real adapter: None", H.pick_gpu([{"name": "Microsoft Basic Display Adapter"}])[0] is None)
chk("name tidied", H.clean_gpu_name("AMD Radeon (TM) R9 200 Series") == "AMD Radeon R9 200 Series")

# ---- fans
c = H.fan_census(asus=["CPU", "GPU"], acpi_devices=5)
chk("ASUS: 2 fans, sure (the 5 ACPI fan devices are not counted)", c["count"] == 2 and c["sure"] and c["acpi"] == 5)
c = H.fan_census(sensor_fans={"Fan #1": 1100, "Fan #2": 850, "Fan #3": 0, "Fan #4": 0})
chk("desktop board: 2 turning, 2 headers idle -> 'at least 2'", c["count"] == 2 and not c["sure"] and c["idle"] == 2)
c = H.fan_census(sensor_fans={"Fan #1": 900, "GPU Fan": 1500}, nvml_fans=2)
chk("card fans already in the sensor list are not counted twice", c["count"] == 2)
c = H.fan_census(sensor_fans={"Fan #1": 900}, nvml_fans=2)
chk("card fans from NVIDIA's driver added", c["count"] == 3)
c = H.fan_census(acpi_devices=3, laptop=True)
chk("only ACPI devices: count not reported (never invented)", c["count"] is None and c["acpi"] == 3)
chk("nothing at all: None", H.fan_census()["count"] is None)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
