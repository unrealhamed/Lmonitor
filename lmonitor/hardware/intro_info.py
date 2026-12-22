"""What the launch intro shows, read instantly (the registry, not WMI, so the brand can appear
one second after start): the maker as a short brand name, the model family, the CPU and GPU names,
and a first guess of laptop or desktop (the full detection, hardware_layout.py, comes later)."""
import os
import re

import psutil

GENERIC = ("system manufacturer", "to be filled by o.e.m.", "default string", "o.e.m.", "oem", "not applicable",
           "system product name", "")
BRANDS = (("asustek", "ASUS"), ("asus", "ASUS"), ("lenovo", "LENOVO"), ("hewlett-packard", "HP"), ("hp", "HP"),
          ("dell", "DELL"), ("alienware", "ALIENWARE"), ("acer", "ACER"), ("micro-star", "MSI"), ("msi", "MSI"),
          ("gigabyte", "GIGABYTE"), ("aorus", "AORUS"), ("razer", "RAZER"), ("samsung", "SAMSUNG"),
          ("microsoft", "MICROSOFT"), ("apple", "APPLE"), ("lg electronics", "LG"), ("huawei", "HUAWEI"),
          ("xiaomi", "XIAOMI"), ("medion", "MEDION"), ("toshiba", "TOSHIBA"), ("dynabook", "DYNABOOK"),
          ("fujitsu", "FUJITSU"), ("gpd", "GPD"), ("asrock", "ASROCK"), ("biostar", "BIOSTAR"), ("nzxt", "NZXT"),
          ("framework", "FRAMEWORK"), ("clevo", "CLEVO"), ("tongfang", "TONGFANG"), ("machenike", "MACHENIKE"))


def brand(maker):
    """'ASUSTeK COMPUTER INC.' -> 'ASUS'; unknown makers: the first word in capitals."""
    m = (maker or "").strip().lower()
    if m in GENERIC:
        return ""
    for key, name in BRANDS:
        if key in m:
            return name
    word = re.sub(r"[^\w-]", "", m.split()[0]) if m.split() else ""
    return word.upper()[:14]


def family(fam, model, brand_name):
    """'ASUS TUF Gaming F15' -> 'TUF Gaming F15' (the maker's name is said already)."""
    for text in (fam, model):
        t = (text or "").strip()
        if t.lower() in GENERIC:
            continue
        t = re.sub(r"_.*$", "", t)                      # 'FX507ZI4_FX507ZI' -> 'FX507ZI4'
        if brand_name:
            t = re.sub(r"(?i)^(%s|asustek computer inc\.?|asus)\s+" % re.escape(brand_name), "", t)
        if t:
            return t[:40]
    return ""


def _reg(path, names):
    out = {}
    if os.name != "nt":
        return out
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            for n in names:
                try:
                    out[n] = str(winreg.QueryValueEx(k, n)[0]).strip()
                except OSError:
                    out[n] = ""
    except OSError:
        pass
    return out


def read(gpu_name=""):
    bios = _reg(r"HARDWARE\DESCRIPTION\System\BIOS",
                ("SystemManufacturer", "SystemProductName", "SystemFamily", "BaseBoardManufacturer", "BaseBoardProduct"))
    cpu = _reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", ("ProcessorNameString",)).get("ProcessorNameString", "")
    b = brand(bios.get("SystemManufacturer")) or brand(bios.get("BaseBoardManufacturer"))
    fam = family(bios.get("SystemFamily"), bios.get("SystemProductName"), b)
    try:
        bat = psutil.sensors_battery() is not None
    except Exception:
        bat = False
    g = (gpu_name or "").strip()
    # the same rule as the Home drawing (hardware_layout.kind_of), from Windows' own answers only
    # (WMI comes later); when nothing tells, a battery decides, so a laptop never flies in as a tower
    from lmonitor.hardware import hardware_layout as hl
    k = hl.kind_of({"native": hl.native_signals()}, bat, g)
    laptop = k == "laptop" or (k == "unknown" and bat)
    m = re.search(r"(i[3579]-\w+|ultra\s+\d\s+\w+)", cpu, re.I) or re.search(r"ryzen\s+(\d+\s+[\w-]+)", cpu, re.I)
    cpu_short = ("Core " + m.group(1)) if m and "intel" in cpu.lower() else ("Ryzen " + m.group(1)) if m else cpu
    gpu_short = re.sub(r"(?i)^(nvidia|amd|intel\(r\)|intel)\s+(geforce\s+)?", "", g)
    gpu_short = re.sub(r"(?i)\s+(laptop\s+)?gpu$", "", gpu_short)
    up = ("rtx", "gtx", "rx", "xt", "xtx", "ti", "gt", "mx", "arc")
    gpu_short = " ".join(w.upper() if w.lower() in up or any(c.isdigit() for c in w) else w[:1].upper() + w[1:]
                         for w in gpu_short.split())
    return {"brand": b, "family": fam, "model": bios.get("SystemProductName", ""), "cpu": cpu_short.strip(),
            "gpu": gpu_short.strip(), "laptop": bool(laptop),
            "board": family("", bios.get("BaseBoardProduct"), brand(bios.get("BaseBoardManufacturer")))}
