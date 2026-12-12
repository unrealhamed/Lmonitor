"""What the "Your PC" Home page draws: this computer's parts, detected from the hardware.

Run once at start (and again when asked) on a background thread; the result is a plain
dictionary the window reads. Nothing is guessed: a part that is not detected is not drawn, an
unknown value is None (the page shows "—").

Sources: Windows' own inventory (CIM / WMI, one PowerShell call), what Lmonitor already read
(SystemInfo: drives, drive letters, battery capacity; NVML; the sensor library) and psutil.
"""
import json
import os
import re

import psutil

PORTABLE = {8, 9, 10, 14, 30, 31, 32}      # Win32_SystemEnclosure.ChassisTypes: laptop-type cases
FORM = {8: "DIMM", 12: "SO-DIMM", 16: "CAMM"}          # Win32_PhysicalMemory.FormFactor
MEMTYPE = {20: "DDR", 21: "DDR2", 24: "DDR3", 26: "DDR4", 34: "DDR5", 35: "LPDDR5", 30: "LPDDR4", 29: "LPDDR3", 28: "LPDDR2"}
BUS = {"17": "NVMe", "11": "SATA", "7": "USB", "8": "RAID"}
MEDIA = {"4": "SSD", "3": "HDD"}

SPECS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "gpu_specs.json")
CHASSIS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "chassis.json")


# ---------------------------------------------------------------- small rules (unit-tested)
def chassis_kind(types, has_battery=False, gpu_name="", mobile=False):
    """'laptop' or 'desktop'. Laptop when the case type says so, or when there is a battery and the
    graphics card is a laptop one, or the maker left the case type open ("Other" / "Unknown") but
    Windows calls it a mobile PC (mobile: Win32_ComputerSystem.PCSystemType 2, 1.40.0: such laptops
    without a graphics card of their own were drawn as a tower). A desktop with a UPS battery stays a
    desktop: its case type is known. Default: desktop."""
    known = []
    for t in types or []:
        try:
            known.append(int(t))
        except (TypeError, ValueError):
            pass
    if any(t in PORTABLE for t in known):
        return "laptop"
    if has_battery and "laptop" in (gpu_name or "").lower():
        return "laptop"
    if has_battery and mobile and not any(t > 2 for t in known):
        return "laptop"
    return "desktop"


def drive_kind(bus, media, model="", pnp="", spindle=None):
    """-> 'nvme' / 'sata_ssd' / 'hdd' / 'emmc' / 'usb' / 'virtual' / 'other': Windows' bus and media
    type (number or text), the device path, the spindle speed and the name (hw_ident.drive_kind)."""
    from lmonitor.hw_ident import drive_kind as dk
    return dk(bus, media, model, pnp, spindle)


def core_split(name, cores, threads):
    """Intel hybrid (12th gen+): P-cores have 2 threads, E-cores 1 -> (p, e) or None."""
    n = (name or "").lower()
    if "intel" not in n or not cores or not threads or threads >= 2 * cores or threads <= cores:
        return None
    p = threads - cores
    e = cores - p
    return (p, e) if p > 0 and e > 0 else None


def cpu_brand(name):
    """The wordmark drawn on the CPU (plain text, no logos) and the model number."""
    n = (name or "").strip()
    low = n.lower()
    if "ryzen" in low:
        m = re.search(r"ryzen\s+(\d+\s+[\w-]+)", n, re.I)
        return "RYZEN", (m.group(1).upper() if m else "")
    if "intel" in low or "core" in low:
        m = re.search(r"(i[3579]-\w+|ultra\s+\d\s+\w+)", n, re.I)
        return "CORE", (m.group(1) if m else "")
    return (n.split()[0].upper() if n else ""), ""


def load_chassis():
    try:
        with open(CHASSIS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def board_size(product):
    """Motherboard size from its model name: 'itx' / 'matx' / 'atx' (unknown: atx)."""
    n = (product or "").lower()
    if "itx" in n or re.search(r"\d{3}e?i\b|\d{3}e?i[-\s]|-i\b", n):
        return "itx"
    if re.search(r"(m-|\bm\b|m\s*plus|m[-\s]?a\b|m[-\s]?k\b|m\s*pro|matx|micro)", n) or re.search(r"\d{3}m\b|\d{3}m[-\s]", n):
        return "matx"
    return "atx"


def _mirror(t):
    """A layout flipped left to right (the case spans x 20 .. 580, so x -> 600 - x)."""
    import copy
    t = copy.deepcopy(t)
    for k in ("cpu", "gpu", "battery"):
        if k in t:
            x, y, w, h = t[k][:4]
            t[k] = [600 - x - w, y] + t[k][2:]
    for k in ("fins", "side_fins", "feet"):
        t[k] = [[600 - r[0] - r[2], r[1], r[2], r[3]] for r in t.get(k, [])]
    t["fans"] = [[600 - f[0], f[1], f[2]] for f in t.get("fans", [])]
    t["board"] = [[600 - p[0], p[1]] for p in t.get("board", [])]
    if "vents" in t:
        t["vents"] = [600 - t["vents"][1], 600 - t["vents"][0]]
    for k in ("ram", "m2"):                     # a 110 / 100 wide row of slots
        if k in t:
            t[k] = [600 - t[k][0] - (110 if k == "ram" else 100), t[k][1]]
    flip = lambda d: re.sub(r"(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", lambda m: "%g,%s" % (600 - float(m.group(1)), m.group(2)), d)
    for k in ("pipes", "pipes_igpu", "air"):
        t[k] = [flip(x) for x in t.get(k, [])]
    return t


def _template(lap, key):
    t = lap.get(key)
    if t and t.get("mirror"):
        base = _mirror(lap[t["mirror"]])
        base["name"] = t.get("name", base.get("name"))
        return base
    return t


def _ident(*parts):
    return " ".join(str(p or "") for p in parts).lower()


def match_model(ident, table=None):
    """The laptop family whose usual layout fits (maker, product name, model / version, SKU, board).
    -> (layout key, family name) or (None, None)."""
    t = load_chassis() if table is None else table
    for m in (t.get("models") or {}).get("list", []):
        if all(w in ident for w in m.get("all", [])) and                 (not m.get("any") or any(w in ident for w in m["any"])) and                 not any(w in ident for w in m.get("none", [])):
            return m["layout"], m.get("name", "")
    return None, None


def chassis(kind, ident, fans=None, discrete=False, table=None):
    """The inside layout to draw on a laptop, and how sure it is:
    'family'   - the model was recognised: its family's usual layout (public teardowns);
    'reported' - not recognised, or the family's fan count differs from what the PC itself reports:
                 a layout with the reported number of fans (positions typical);
    'estimate' - nothing known: two fans with a graphics card of its own, else one (a guess).
    -> (key, template, level, family name). Desktops: (None, None, None, None)."""
    t = load_chassis() if table is None else table
    lap = t.get("laptop", {})
    if kind != "laptop":
        return None, None, None, None
    by_count = {1: "one-fan", 2: "two-fan", 3: "three-fan"}
    key, name = match_model(ident, t)
    level = "family" if key in lap else None
    if level:
        n = len(_template(lap, key).get("fans", []))
        if fans and fans != n and fans in by_count:
            key, level = by_count[fans], "reported"
    elif fans in by_count:
        key, level = by_count[fans], "reported"
    else:
        key, level = ("two-fan" if discrete else "one-fan"), "estimate"
    return key, _template(lap, key), level, name or ""


def load_specs():
    try:
        with open(SPECS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def gpu_spec(name, specs=None):
    """Length (mm), slots and power connector for drawing a desktop card - from the table, else
    a neutral fallback (2 slots, 8-pin). Only the shape: values on screen come from sensors."""
    specs = load_specs() if specs is None else specs
    low = (name or "").lower()
    best = None
    for key, v in specs.get("cards", {}).items():
        if key in low and (best is None or len(key) > len(best[0])):
            best = (key, v)
    out = {"length": 300, "slots": 2, "connector": "8-pin x2", "known": False}
    if best:
        out.update(best[1])
        out["known"] = True
    return out


# ---------------------------------------------------------------- Windows inventory
SCRIPT = (
    "$o=@{};"
    "$o.chassis=@((Get-CimInstance Win32_SystemEnclosure -EA SilentlyContinue).ChassisTypes);"
    "$o.ram=@(Get-CimInstance Win32_PhysicalMemory -EA SilentlyContinue | Select-Object Capacity,"
    "ConfiguredClockSpeed,Speed,DeviceLocator,BankLabel,FormFactor,SMBIOSMemoryType,Manufacturer,PartNumber);"
    "$o.slots=@((Get-CimInstance Win32_PhysicalMemoryArray -EA SilentlyContinue).MemoryDevices);"
    "$o.cycles=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryCycleCount -EA SilentlyContinue).CycleCount);"
    "$o.cpu=@(Get-CimInstance Win32_Processor -EA SilentlyContinue | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors);"
    "$o.sys=@(Get-CimInstance Win32_ComputerSystem -EA SilentlyContinue | Select-Object Manufacturer,Model,SystemFamily,SystemSKUNumber,PCSystemType);"
    "$o.prod=@(Get-CimInstance Win32_ComputerSystemProduct -EA SilentlyContinue | Select-Object Name,Version);"
    "$o.board=@(Get-CimInstance Win32_BaseBoard -EA SilentlyContinue | Select-Object Manufacturer,Product);"
    "$o.acpifans=@(Get-CimInstance Win32_PnPEntity -EA SilentlyContinue | Where-Object { $_.PNPDeviceID -like 'ACPI\\PNP0C0B*' }).Count;"
    "$o | ConvertTo-Json -Compress -Depth 4")


def inventory(timeout=25):
    try:
        from lmonitor.engine import powershell
        d = json.loads(powershell(SCRIPT, timeout) or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _list(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


# ---------------------------------------------------------------- the layout
def build(inv, info=None, host=None, gpu=None, battery=None):
    """inv: inventory() result. info: SystemInfo (drives, battery capacity). host / gpu: the
    sensor readers. -> the layout dictionary (plain data)."""
    cpu_rows = _list(inv.get("cpu"))
    c0 = cpu_rows[0] if cpu_rows else {}
    cname = (getattr(host, "cpu_name_raw", "") or str(c0.get("Name") or "")).strip()
    cores = c0.get("NumberOfCores") or psutil.cpu_count(logical=False)
    threads = c0.get("NumberOfLogicalProcessors") or psutil.cpu_count()
    brand, model = cpu_brand(cname)
    split = core_split(cname, cores, threads)

    # the graphics card: every display adapter Windows lists (old cards too, where the sensor
    # library reads nothing), classified by PCI vendor + each generation's integrated parts +
    # DXGI video memory; the discrete one is the card - not the first one listed (hw_ident)
    from lmonitor import hw_ident
    sname = (gpu.display_name() if gpu is not None else "") or ""
    ads = list(getattr(info, "gpu_adapters", []) or []) if info is not None else []
    if not ads and info is not None:
        ads = [{"name": n, "pnp": ""} for n, _ in getattr(info, "gpu_drivers", [])]
    try:
        from lmonitor.qt.gpu_pick import adapter_memory
        mem = adapter_memory()
    except Exception:
        mem = {}
    for a in ads:
        a["dedicated_mb"] = mem.get(a["name"].strip())
    main, others = hw_ident.pick_gpu(ads)
    if main is None and sname:
        main, others = hw_ident.pick_gpu([{"name": sname, "pnp": ""}])
    gname = main["name"] if main else sname
    if sname and main and sname.lower() in main["name"].lower():
        gname = main["name"]            # the sensor's name is lower case: Windows' spelling
    names = [a["name"] for a in ([main] if main else []) + others]
    discrete = bool(gpu is not None and getattr(gpu, "available", False)) or bool(main and main["cls"] == "discrete")
    fans = None
    try:
        if gpu is not None and getattr(gpu, "available", False):
            import pynvml
            fans = int(pynvml.nvmlDeviceGetNumFans(gpu.handle)) or None   # laptops: 0
    except Exception:
        fans = None

    bat = battery if battery is not None else psutil.sensors_battery()
    bat = bat or None                   # battery=False: "no battery" (tests)
    sysrow = (_list(inv.get("sys")) or [{}])[0] or {}
    kind = chassis_kind(_list(inv.get("chassis")), bat is not None, gname, str(sysrow.get("PCSystemType")) == "2")

    sticks = []
    for i, m in enumerate(_list(inv.get("ram"))):
        try:
            gb = round(int(m.get("Capacity") or 0) / 1024 ** 3)
        except (TypeError, ValueError):
            gb = None
        mtype = MEMTYPE.get(m.get("SMBIOSMemoryType"), "")
        sticks.append({"slot": str(m.get("DeviceLocator") or m.get("BankLabel") or "Slot %d" % (i + 1)).strip(),
                       "gb": gb or None,
                       "speed": m.get("ConfiguredClockSpeed") or m.get("Speed") or None,
                       # LPDDR chips are soldered to the board unless the firmware names a module
                       "form": FORM.get(m.get("FormFactor"), "") or ("soldered" if mtype.startswith("LPDDR") else ""),
                       "type": mtype,
                       "maker": str(m.get("Manufacturer") or "").strip()})
    slots = sum(int(x or 0) for x in _list(inv.get("slots"))) or len(sticks)
    slots = max(slots, len(sticks))

    drives = []
    letters = {}
    for L, num in (getattr(info, "letter_disk", {}) or {}).items():
        letters.setdefault(str(num), []).append(L + ":")
    for d in (getattr(info, "disks", []) or []):
        k = drive_kind(d.get("bus"), d.get("media"), d.get("name", ""), d.get("pnp", ""), d.get("spindle"))
        if k in ("usb", "virtual"):
            continue                    # a USB stick / a virtual disk is not inside the PC
        size = d.get("size")
        drives.append({"id": str(d.get("id")), "model": d.get("name") or "", "kind": k,
                       "size_gb": round(size / 1e9) if size else None,
                       "letters": sorted(letters.get(str(d.get("id")), []))})
    drives.sort(key=lambda x: (x["letters"][0] if x["letters"] else "Z:", x["id"]))

    cyc = [c for c in _list(inv.get("cycles")) if isinstance(c, (int, float)) and c > 0]
    bw = getattr(info, "battery_wmi", None) if info is not None else None
    battery_d = None
    if bat is not None:
        battery_d = {"design_wh": round(bw[0] / 1000, 1) if bw and bw[0] else None,
                     "full_wh": round(bw[1] / 1000, 1) if bw and bw[1] else None,
                     "health": min(100, round(bw[1] / bw[0] * 100)) if bw and bw[0] else None,
                     "cycles": int(cyc[0]) if cyc else None}       # 0 = not reported: hidden

    spec = gpu_spec(gname) if discrete and kind == "desktop" else None
    if spec is not None and fans:
        spec["fans"] = max(1, min(3, fans))
    layout = {
        "ready": True, "kind": kind,
        "cpu": {"name": cname, "brand": brand, "model": model, "cores": cores, "threads": threads,
                "p_cores": split[0] if split else None, "e_cores": split[1] if split else None},
        "gpu": {"name": gname, "discrete": discrete, "fans": fans, "spec": spec,
                "vendor": main["vendor"] if main else hw_ident.gpu_vendor(gname),
                "vram_mb": main.get("dedicated_mb") if main else None,
                "integrated": [n for n in names if n and n.lower() != gname.lower()]},
        "ram": {"slots": slots, "sticks": sticks,
                "total_gb": round(psutil.virtual_memory().total / 1024 ** 3)},
        "drives": drives,
        "battery": battery_d,
    }
    # the shape: laptop family -> its usual inside layout; desktop -> case size from the board
    brow = (_list(inv.get("board")) or [{}])[0] or {}
    asus_fans = None
    asus_names = None
    try:
        from lmonitor.engine import AsusFans
        if AsusFans.available():
            asus_names = [n for n, _ in AsusFans.fans()]
            asus_fans = len(asus_names)
    except Exception:
        asus_fans = None
    try:
        acpi = int(inv.get("acpifans") or 0)
    except (TypeError, ValueError):
        acpi = 0
    layout["fans"] = hw_ident.fan_census(asus=asus_names, nvml_fans=fans if discrete else None,
                                         acpi_devices=acpi, laptop=kind == "laptop")
    model = str(sysrow.get("Model") or "").strip()
    family = str(sysrow.get("SystemFamily") or "").strip()
    prow = (_list(inv.get("prod")) or [{}])[0] or {}
    version = str(prow.get("Version") or "").strip()          # Lenovo: "Legion 5 15ACH6H" (Model is "82JU")
    sku = str(sysrow.get("SystemSKUNumber") or "").strip()
    ident = _ident(sysrow.get("Manufacturer"), family, model, version, prow.get("Name"), sku,
                   brow.get("Manufacturer"), brow.get("Product"))
    key, tpl, level, fam_name = chassis(kind, ident, asus_fans, discrete)
    size = board_size(brow.get("Product"))
    dtab = load_chassis().get("desktop", {})
    layout["system"] = {"maker": str(sysrow.get("Manufacturer") or "").strip(), "model": model, "family": family,
                        "version": version, "sku": sku,
                        "board": str(brow.get("Product") or "").strip(), "fans_reported": asus_fans}
    layout["chassis"] = ({"key": key, "laptop": tpl, "level": level, "family": fam_name, "fans_reported": asus_fans}
                         if kind == "laptop" and tpl
                         else {"key": size, "desktop": dtab.get(size)} if kind != "laptop" else None)
    # the power supply: only what the firmware itself describes (SMBIOS type 39); a power supply
    # that reports itself over USB is read live (backend: "psu"). Nothing else can identify one.
    try:
        psus = hw_ident.smbios_psus() if kind != "laptop" else []
    except Exception:
        psus = []
    layout["psu"] = psus[0] if psus else None
    layout["summary"] = summary(layout)
    return layout


def summary(L):
    """'Laptop · Core i7-12700H · RTX 4070 Laptop · 2 × 8 GB'"""
    parts = ["Laptop" if L["kind"] == "laptop" else "Desktop PC"]
    c = L["cpu"]
    if c["brand"] and c["model"]:
        parts.append(("Ryzen " if c["brand"] == "RYZEN" else "Core ") + c["model"])
    elif c["name"]:
        parts.append(c["name"])
    g = L["gpu"]
    if g["discrete"] and g["name"]:
        parts.append(re.sub(r"(?i)^(nvidia|amd|intel)\s+(geforce\s+)?", "", g["name"]).replace(" GPU", ""))
    elif not g["discrete"]:
        parts.append("Integrated graphics")
    st = L["ram"]["sticks"]
    if st and all(s["gb"] == st[0]["gb"] for s in st) and st[0]["gb"]:
        parts.append("%d × %d GB" % (len(st), st[0]["gb"]))
    elif L["ram"]["total_gb"]:
        parts.append("%d GB" % L["ram"]["total_gb"])
    if len(L["drives"]) > 1:
        parts.append("%d drives" % len(L["drives"]))
    return " · ".join(parts)


if __name__ == "__main__":          # python -m lmonitor.hardware_layout : print what this PC has
    print(json.dumps(build(inventory()), indent=2))
