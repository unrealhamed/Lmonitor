"""Identify drives, graphics cards and fans from several Windows sources, old hardware included.

Every rule here works on what Windows / the drivers report - nothing is invented. Each answer is
built from the strongest signal available and falls back step by step:

Drives (drive_kind):
  1. the storage stack's bus type (MSFT_PhysicalDisk.BusType: NVMe, SATA, USB, SD / MMC ...)
  2. the device path (Win32_DiskDrive.PNPDeviceID: "SCSI\\DISK&VEN_NVME&..." - NVMe drives behind
     Intel RST / VMD or an old vendor driver report bus "RAID" or "SCSI" but keep VEN_NVME here)
  3. the media type, then the spindle speed (0 = no spinning platters = solid state)
  4. last: the model name (NVMe / PCIe in it, or a known NVMe controller family)
  "other" stays "other" (shown as "Drive"), never a guessed "SSD".

Graphics (gpu_vendor / gpu_class / pick_gpu):
  the PCI vendor id from the device path (VEN_10DE NVIDIA, VEN_1002 / 1022 AMD, VEN_8086 Intel),
  then name rules that know the integrated parts of each generation (Intel HD / UHD / Iris / Arc
  "Graphics"; AMD APUs: "Radeon(TM) Graphics", Vega N, R2..R7 Graphics, HD xxxxD / xxxxG, 6x0M /
  7x0M / 8x0M), then the dedicated video memory (DXGI, 64-bit, unlike WMI's AdapterRAM).
  Virtual / remote adapters are ignored. The card shown is the discrete one when there is one -
  not simply the first adapter Windows lists (that is often the integrated one).

Fans (fan_census):
  only sources that name real fans count: the ASUS ACPI driver (a presence bit per fan),
  NVIDIA's driver (fans on the card), the sensor library's fan inputs that have turned at least
  once. Windows' "ACPI Fan" devices / Win32_Fan are NOT fans (they are cooling levels of thermal
  zones: 5 of them on a 2-fan laptop, measured) - they only tell that the PC has active cooling.
"""
import re

# ---------------------------------------------------------------- drives
BUS_TYPE = {"0": "Unknown", "1": "SCSI", "2": "ATAPI", "3": "ATA", "4": "1394", "5": "SSA", "6": "Fibre Channel",
            "7": "USB", "8": "RAID", "9": "iSCSI", "10": "SAS", "11": "SATA", "12": "SD", "13": "MMC",
            "14": "Virtual", "15": "File Backed Virtual", "16": "Storage Spaces", "17": "NVMe", "18": "SCM", "19": "UFS"}
MEDIA_TYPE = {"0": "Unspecified", "3": "HDD", "4": "SSD", "5": "SCM"}
# NVMe controller / drive families whose names do not say "NVMe" (fallback only, after the
# bus, the device path and the media type)
NVME_FAMILY = re.compile(
    r"(\bmzv[lkp]\w*|\bmz[1-9]l\w*|\bpm9[0-9]\w|\bsm9[0-9]\w|"           # Samsung OEM (PM951, PM981, PM9A1, SM961 ...)
    r"\b(pc|wd)\s?sn\d{3}|\bsn[57]\d0\b|\bsdbpn\w+|\bsdapn\w+|\bsddp\w+|"  # WD / SanDisk
    r"\bhfs\d{3}gd\w+|\b(pc|bc|p)\d{3}\b.*(hynix|nvme)|hynix.*\b(pc|bc)\d{3}\b|"  # SK hynix PC401 / BC501 / PC711
    r"\bssdpe\w+|\bssdpek\w+|\bintel.*\b(600p|660p|665p|670p|760p|h10|h20)\b|"     # Intel
    r"\bkxg\w+|\bkbg\w+|\bthnsn\w+|\bxg[3-8]\b|\bbg[3-6]\b|"              # Toshiba / KIOXIA
    r"\bct\d{3,4}p\d\w*|\bmicron\s+(2[1-4]\d0|3400|3500)\b|"              # Crucial P1/P2/P5, Micron 2200 ...
    r"\bsnv[s\d]\w*|\bsa2000\w*|\bkc[23]000\w*|\bom8\w+|"                  # Kingston
    r"\bsx[68]\d{3}\w*|\bgammix\b|\blegend\s?[789]\d0\b|"                 # ADATA / XPG
    r"\bmp[56]\d0\b|\b980\s?pro\b|\b970\s?(evo|pro)\b|\b960\s?(evo|pro)\b|\b950\s?pro\b|\b990\s?(evo|pro)\b)",
    re.I)


def drive_kind(bus=None, media=None, model="", pnp="", spindle=None):
    """-> 'nvme' / 'sata_ssd' / 'hdd' / 'emmc' / 'usb' / 'virtual' / 'other'."""
    b = BUS_TYPE.get(str(bus), str(bus or ""))
    m = MEDIA_TYPE.get(str(media), str(media or ""))
    p = (pnp or "").upper()
    name = model or ""
    if b == "USB" or p.startswith("USBSTOR\\") or "\\USBSTOR" in p:
        return "usb"
    if b in ("Virtual", "File Backed Virtual") or "VEN_MSFT&PROD_VIRTUAL" in p:
        return "virtual"
    if b == "NVMe" or "VEN_NVME" in p or p.startswith("NVME\\") or re.search(r"\bnvme\b", name, re.I):
        return "nvme"
    if b in ("SD", "MMC") or re.search(r"\bemmc\b|\bmmc\b", name, re.I) or "SD\\DISK" in p:
        return "emmc"
    if m == "HDD":
        return "hdd"
    sp = None
    try:
        sp = int(spindle) if spindle not in (None, "") else None
    except (TypeError, ValueError):
        sp = None
    if sp is not None and sp >= 0xFFFFFFFF:
        sp = None                                       # "unknown"
    solid = m in ("SSD", "SCM") or sp == 0
    if b in ("RAID", "SCSI", "Unknown", "", "SAS", "Storage Spaces") and (re.search(r"\bpcie\b|\bm\.2\s*pcie", name, re.I) or NVME_FAMILY.search(name)):
        return "nvme"                                   # behind Intel RST / VMD or an old driver
    if solid:
        return "sata_ssd"
    if sp is not None and sp > 0:
        return "hdd"
    if b in ("SATA", "ATA") and re.search(r"\bssd\b|solid", name, re.I):
        return "sata_ssd"
    if re.search(r"\bssd\b", name, re.I) and not re.search(r"\bsshd\b|hybrid", name, re.I):
        return "sata_ssd"
    return "other"


# ---------------------------------------------------------------- graphics
VIRTUAL_GPU = re.compile(r"basic (display|render)|remote display|virtual|hyper-v|vmware|virtualbox|parsec|citrix|"
                         r"spacedesk|idd ?sample|meta virtual|displaylink|qxl|red hat|virtio|mirage", re.I)
AMD_IGPU = re.compile(
    r"radeon\s*(\(tm\))?\s*graphics\s*$|radeon\s*(\(tm\))?\s*(rx\s*)?vega\s*\d+\s*graphics|"   # Ryzen APUs
    r"radeon\s*(\(tm\))?\s*r[2-7]\s*graphics|"                                                  # A-series APUs
    r"radeon\s*(\(tm\))?\s*hd\s*\d{4}[dg]\b|"                                                   # HD 7660D / 6520G
    r"radeon\s*(\(tm\))?\s*[678]\d0m\b|radeon\s*(\(tm\))?\s*(610|660|680|740|760|780|880|890)m?\s*(graphics)?\s*$|"
    r"radeon\s*(\(tm\))?\s*hd\s*(8[1-4]\d0|6[2-4]\d0)\b(?!m)", re.I)                          # Kabini / Mullins / Llano
INTEL_DGPU = re.compile(r"\barc\s*(\(tm\))?\s*(a|b|pro\s*a)\d{2,3}|iris\s*(\(r\))?\s*xe\s*max|\bdg[12]\b", re.I)
VENDORS = {"10DE": "nvidia", "1002": "amd", "1022": "amd", "8086": "intel", "1414": "microsoft",
           "5143": "qualcomm", "1A03": "aspeed", "102B": "matrox", "15AD": "vmware", "80EE": "virtualbox", "1AB8": "parallels"}


def gpu_vendor(name="", pnp="", vendor_id=None):
    """'nvidia' / 'amd' / 'intel' / 'qualcomm' / ... / '' from the PCI vendor id, else the name."""
    if vendor_id:
        v = VENDORS.get("%04X" % int(vendor_id))
        if v:
            return v
    m = re.search(r"VEN_([0-9A-F]{4})", (pnp or "").upper())
    if m and m.group(1) in VENDORS:
        return VENDORS[m.group(1)]
    n = (name or "").lower()
    for key, v in (("nvidia", "nvidia"), ("geforce", "nvidia"), ("quadro", "nvidia"), ("tesla", "nvidia"), ("titan", "nvidia"),
                   ("radeon", "amd"), ("firepro", "amd"), ("amd", "amd"), ("ati ", "amd"),
                   ("intel", "intel"), ("iris", "intel"), ("uhd graphics", "intel"), ("hd graphics", "intel"),
                   ("adreno", "qualcomm"), ("qualcomm", "qualcomm")):
        if key in n:
            return v
    return ""


def gpu_class(name="", vendor="", dedicated_mb=None):
    """'discrete' / 'integrated' / 'virtual' / 'unknown' for one display adapter."""
    n = (name or "").strip()
    if not n or VIRTUAL_GPU.search(n) or vendor in ("microsoft", "vmware", "virtualbox", "parallels"):
        return "virtual"
    v = vendor or gpu_vendor(n)
    if v == "nvidia":
        return "discrete"                               # every GeForce / Quadro / NVS / RTX on a PC
    if v == "intel":
        return "discrete" if INTEL_DGPU.search(n) else "integrated"
    if v == "amd":
        return "integrated" if AMD_IGPU.search(n) else "discrete"
    if v == "qualcomm":
        return "integrated"
    if v in ("aspeed", "matrox"):
        return "integrated"                             # server board video
    if dedicated_mb is not None:
        return "discrete" if dedicated_mb >= 1024 else "integrated"
    return "unknown"


def clean_gpu_name(name):
    """'AMD Radeon (TM) R9 200 Series' -> 'AMD Radeon R9 200 Series'; trademarks and spaces tidied."""
    n = re.sub(r"\((tm|r|c)\)|™|®", "", name or "", flags=re.I)
    return re.sub(r"\s+", " ", n).strip()


def pick_gpu(adapters):
    """adapters: [{name, pnp, dedicated_mb}] (any order). -> (main, others): main is the discrete
    card when there is one (the most video memory first), else the integrated one; virtual and
    remote adapters are left out. main is None when there is no real adapter."""
    real = []
    for i, a in enumerate(adapters or []):
        nm = clean_gpu_name(a.get("name"))
        v = gpu_vendor(nm, a.get("pnp"), a.get("vendor_id"))
        c = gpu_class(nm, v, a.get("dedicated_mb"))
        if c == "virtual":
            continue
        real.append(dict(a, name=nm, vendor=v, cls=c, order=i))
    if not real:
        return None, []
    rank = {"discrete": 0, "unknown": 1, "integrated": 2}
    real.sort(key=lambda a: (rank.get(a["cls"], 3), -(a.get("dedicated_mb") or 0), a["order"]))
    return real[0], real[1:]


# ---------------------------------------------------------------- fans
def fan_census(asus=None, nvml_fans=None, sensor_fans=None, acpi_devices=0, laptop=False):
    """How many fans the PC has, and how sure that is.
    asus: [names] the ASUS driver reports present (None: no ASUS driver).
    nvml_fans: fans on an NVIDIA card (None: not known; laptops report 0 = the card has none of its own).
    sensor_fans: {name: max RPM seen this run} from the sensor library (motherboard headers, card fans).
    acpi_devices: Windows' ACPI fan devices (only evidence of active cooling, never a count).
    -> {count, source, sure, spinning, idle, acpi}: count None = not reported by anything readable."""
    sensor_fans = sensor_fans or {}
    turned = [n for n, r in sensor_fans.items() if r and r > 0]
    idle = [n for n, r in sensor_fans.items() if not r]         # a header that never turned: no fan, or stopped
    out = {"count": None, "source": None, "sure": False, "spinning": len(turned), "idle": len(idle),
           "acpi": int(acpi_devices or 0)}
    if asus:
        out.update(count=len(asus), source="asus", sure=True)   # a presence bit per fan
        return out
    n = len(turned)
    if nvml_fans and not any(re.search(r"gpu", k, re.I) for k in turned):
        n += int(nvml_fans)                                     # the card's fans, not in the sensor list
    if n:
        # fans that turned at least once are real; a stopped fan (semi-passive card, idle laptop)
        # or an empty header cannot be told apart, so the count may be low: "at least"
        out.update(count=n, source="sensors", sure=not idle)
        return out
    if nvml_fans:
        out.update(count=int(nvml_fans), source="gpu", sure=False)
    return out
