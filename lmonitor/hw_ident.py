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
import os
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

# SATA drives on an M.2 stick, by the maker's part number (only when the drive does not say its form factor)
M2_SATA = re.compile(r"\bm\.2\b|\bmzn(ln|lh|ty|te|lf)\w*|\bmtfddav\w*|\bssdsck\w*|\bsm2280s3\w*|\bct\d+mx\d+ssd4\b|\bwds\d+[gt]\d?b0b\b", re.I)
# solid drives that only exist as SATA ones
SATA_FAMILY = re.compile(r"\b8[4-7]0\s?(evo|pro|qvo)\b|\bct\d+(mx|bx)\d+ssd\d\b|\bsa400\w*|\bsuv\d{3}\w*|\bssdsc2\w*|\bmtfddak\w*|\bmz7\w+|\bsdssd[ah]\w*|\bwds\d+[gt]\d?b0a\b", re.I)


def drive_kind(bus=None, media=None, model="", pnp="", spindle=None, form=""):
    """-> 'nvme' / 'sata_ssd' (2.5" case) / 'sata_m2' (an M.2 or mSATA stick) / 'hdd' / 'emmc' / 'usb' / 'virtual' / 'other'."""
    b = BUS_TYPE.get(str(bus), str(bus or ""))
    m = MEDIA_TYPE.get(str(media), str(media or ""))
    p = (pnp or "").upper()
    name = model or ""
    if b == "USB" or p.startswith("USBSTOR\\") or "\\USBSTOR" in p:
        return "usb"
    if b in ("Virtual", "File Backed Virtual") or "VEN_MSFT&PROD_VIRTUAL" in p:
        return "virtual"
    if b == "NVMe" or "VEN_NVME" in p or p.startswith("NVME\\") or (b not in ("SATA", "ATA") and re.search(r"\bnvme\b", name, re.I)):
        return "nvme"                                   # (a name never turns a SATA drive into an NVMe one)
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
    stick = form in ("M.2", "mSATA") or (not form and bool(M2_SATA.search(name)))
    sata = "sata_m2" if stick else "sata_ssd"
    if b in ("RAID", "SCSI", "Unknown", "", "SAS", "Storage Spaces") and (re.search(r"\bpcie\b|\bm\.2\s*pcie", name, re.I) or NVME_FAMILY.search(name)):
        return "nvme"                                   # behind Intel RST / VMD or an old driver
    if solid:
        # behind a RAID / SCSI driver only a drive that answered as an ATA one (form) or has a known SATA name is
        # SATA: anything else solid there could be NVMe too
        if b in ("SATA", "ATA") or form or stick or SATA_FAMILY.search(name):
            return sata
        return "other"
    if sp is not None and sp > 0:
        return "hdd"
    if b in ("SATA", "ATA") and re.search(r"\bssd\b|solid", name, re.I) and not re.search(r"\bsshd\b|hybrid", name, re.I):
        return sata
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


# ---------------------------------------------------------------- the power supply (SMBIOS type 39)
def _smbios_raw():
    """The raw SMBIOS table (GetSystemFirmwareTable 'RSMB'), no admin rights needed; b"" when unreadable."""
    if os.name != "nt":
        return b""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        sig = 0x52534D42                                    # 'RSMB'
        n = k.GetSystemFirmwareTable(sig, 0, None, 0)
        if n <= 8:
            return b""
        buf = ctypes.create_string_buffer(n)
        if k.GetSystemFirmwareTable(sig, 0, buf, n) != n:
            return b""
        return buf.raw[8:]                                  # skip the RawSMBIOSData header
    except Exception:
        return b""


def smbios_structs(raw):
    """[(type, formatted bytes, [strings])] of an SMBIOS table."""
    out, i = [], 0
    while i + 4 <= len(raw):
        t, ln = raw[i], raw[i + 1]
        if ln < 4 or i + ln > len(raw):
            break
        fmt = raw[i:i + ln]
        j = i + ln
        strings = []
        while j + 1 < len(raw) and not (raw[j] == 0 and raw[j + 1] == 0):
            e = raw.index(b"\0", j)
            strings.append(raw[j:e].decode("latin-1", "replace").strip())
            j = e + 1
            if j < len(raw) and raw[j] == 0:
                break
        j = max(j, i + ln) + (1 if j > i + ln and raw[j:j + 1] == b"\0" else 2)
        out.append((t, fmt, strings))
        if t == 127:                                        # end of table
            break
        i = j
    return out


GENERIC_PSU = ("to be filled by o.e.m.", "default string", "not specified", "o.e.m.", "oem", "none", "")


def smbios_psus(raw=None):
    """Power supplies the firmware describes (SMBIOS type 39 "System Power Supply"); most custom
    desktops have none, some prebuilt ones do. -> [{maker, model, name, watts}] with only what is
    filled in (watts None when the firmware says "unknown")."""
    raw = _smbios_raw() if raw is None else raw
    out = []
    for t, fmt, strs in smbios_structs(raw):
        if t != 39 or len(fmt) < 0x0E:
            continue

        def s(off):
            n = fmt[off] if off < len(fmt) else 0
            v = strs[n - 1] if 0 < n <= len(strs) else ""
            return "" if v.lower() in GENERIC_PSU else v
        watts = None
        if len(fmt) >= 0x0E:
            w = fmt[0x0C] | fmt[0x0D] << 8
            if w and w != 0x8000:                           # 0x8000 = unknown; the value is in watts
                watts = w
        p = {"maker": s(0x07), "model": s(0x0A), "name": s(0x06), "watts": watts}
        if p["maker"] or p["model"] or p["name"] or watts:
            out.append(p)
    return out


# ---------------------------------------------------------------- fan channels (desktop map, 1.28.1)
SAME_FAN_SAMPLES = 5          # readings in a row that must agree before two channels count as one fan


def fan_channels(sensors, memo):
    """Every fan channel the sensor library reads (motherboard / controller headers; not the graphics
    card's own fans, not the power supply's), with what is known about it:
      state "spinning"   - turning now
            "stopped"    - turned earlier this run, stands still now (a real fan, e.g. 0 dB mode)
            "idle"       - a channel that has never shown a speed: an empty header or a stopped fan,
                           cannot be told apart - NOT counted as a fan
            "unreadable" - the channel gave no value this time
      confirmed - True once it has turned (a real fan on it)
      dup_of    - the key of another channel that keeps reporting the same speed (the same physical
                  fan read through two chips): drawn once.
    sensors: [(hardware type, hardware name, sensor type, sensor name, value)]; memo: a dict kept
    between calls (highest speed seen per channel, agreement counters)."""
    seen = memo.setdefault("max", {})
    agree = memo.setdefault("agree", {})
    out = []
    for kind, hw, st, sn, v in sensors:
        if st != "Fan" or kind.startswith("Gpu") or kind == "Psu":
            continue
        key = "%s/%s/%s" % (kind, hw, sn)
        if v is not None and v > 0:
            seen[key] = max(seen.get(key, 0), v)
        rpm = None if v is None else round(v)
        state = "unreadable" if v is None else "spinning" if v > 0 else "stopped" if seen.get(key, 0) > 0 else "idle"
        out.append({"key": key, "hw": hw, "name": sn, "rpm": rpm, "state": state,
                    "confirmed": seen.get(key, 0) > 0, "dup_of": None})
    # the same physical fan through two chips: different hardware, the same speed, again and again
    for i, a in enumerate(out):
        for b in out[i + 1:]:
            if a["hw"] == b["hw"]:
                continue
            pk = a["key"] + "|" + b["key"]
            ra, rb = a["rpm"], b["rpm"]
            if ra and rb and ra > 300 and rb > 300:
                agree[pk] = agree.get(pk, 0) + 1 if abs(ra - rb) <= max(15, 0.01 * max(ra, rb)) else 0
            if agree.get(pk, 0) >= SAME_FAN_SAMPLES and b["dup_of"] is None:
                b["dup_of"] = a["key"]
    return out
