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
NOT_A_CASE = {1, 2, 12}                    # Other, Unknown, Docking station: say nothing about the PC itself
MOBILE_ROLES = {2, 8}                      # Windows' platform role: Mobile, Slate
DESK_ROLES = {1, 3, 4, 5, 6, 7}            # Desktop, Workstation, servers, Appliance PC
FORM = {8: "DIMM", 12: "SO-DIMM", 16: "CAMM"}          # Win32_PhysicalMemory.FormFactor
MEMTYPE = {20: "DDR", 21: "DDR2", 24: "DDR3", 26: "DDR4", 34: "DDR5", 35: "LPDDR5", 30: "LPDDR4", 29: "LPDDR3", 28: "LPDDR2"}

SPECS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "gpu_specs.json")
LOOKS_FILE = os.path.join(os.path.dirname(SPECS_FILE), "gpu_looks.json")
CHASSIS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "chassis.json")


# ---------------------------------------------------------------- small rules (unit-tested)
def chassis_kind(types, has_battery=False, gpu_name="", mobile=None, lid=None, ups=False):
    """'laptop', 'desktop' or 'unknown' (1.40.1: when nothing tells, the page shows no drawing
    rather than a tower; before, "don't know" was "desktop" and old laptops whose WMI timed out
    were drawn as towers). Never from the age or the model of the CPU / GPU alone.
      types:  the case types (SMBIOS enclosure, from the firmware or WMI)
      mobile: Windows calls it a mobile PC (True), a desktop / server (False), or does not say (None)
      lid:    the firmware has a lid switch (True / False / None = not read)
      ups:    the battery is a UPS (short-term batteries): not a laptop's
    Laptop: a laptop-type case; or a real battery with a lid, or with a laptop graphics card, or on a
    PC Windows calls mobile whose case type is left open. Desktop: a desktop-type case; or no battery
    and no lid where Windows said anything; or a UPS / battery on a PC Windows calls a desktop."""
    known = []
    for t in types or []:
        try:
            known.append(int(t))
        except (TypeError, ValueError):
            pass
    bat = bool(has_battery) and not ups
    desk_case = any(t not in PORTABLE and t not in NOT_A_CASE for t in known)
    if any(t in PORTABLE for t in known):
        return "laptop"
    if bat and (lid or "laptop" in (gpu_name or "").lower()):
        return "laptop"
    if bat and mobile and not desk_case:
        return "laptop"
    if desk_case:
        return "desktop"
    if lid and mobile:
        return "laptop"                         # a laptop without its battery
    if not bat and lid is not True and (mobile is not None or lid is not None):
        return "desktop"
    if bat and mobile is False and lid is not True:
        return "desktop"                        # a desktop on a UPS
    return "unknown"


def mobile_of(pc_system_type=None, role=None):
    """True / False / None from WMI's PCSystemType and Windows' platform role (both from the
    firmware's ACPI table); either one saying mobile is enough."""
    vals = []
    for v in (pc_system_type, role):
        try:
            vals.append(int(v))
        except (TypeError, ValueError):
            pass
    if any(v in MOBILE_ROLES for v in vals):
        return True
    if any(v in DESK_ROLES for v in vals):
        return False
    return None


def native_signals():
    """What tells a laptop from a desktop, read straight from Windows and the firmware in about a
    millisecond, without WMI / PowerShell (on old or busy PCs those time out): the SMBIOS case types,
    Windows' platform role, the lid switch and whether the battery is a UPS. Missing = None."""
    out = {"chassis": [], "role": None, "lid": None, "ups": False}
    if os.name != "nt":
        return out
    try:
        from lmonitor.hardware import hw_ident
        out["chassis"] = [fmt[5] & 0x7F for t, fmt, _ in hw_ident.smbios_structs(hw_ident._smbios_raw())
                          if t == 3 and len(fmt) > 5]
    except Exception:
        pass
    try:
        import ctypes
        pw = ctypes.windll.powrprof
        out["role"] = int(pw.PowerDeterminePlatformRoleEx(2))       # POWER_PLATFORM_ROLE_V2
        caps = (ctypes.c_ubyte * 76)()                              # SYSTEM_POWER_CAPABILITIES
        if pw.GetPwrCapabilities(caps):
            out["lid"] = bool(caps[2])                              # LidPresent
            out["ups"] = bool(caps[12]) or (bool(caps[30]) and bool(caps[31]))   # UpsPresent / short-term batteries
    except Exception:
        pass
    return out


def kind_of(inv, has_battery, gpu_name=""):
    """chassis_kind() from an inventory (WMI's answers and, under "native", Windows' own)."""
    nat = inv.get("native") or {}
    sysrow = (_list(inv.get("sys")) or [{}])[0] or {}
    return chassis_kind(_list(inv.get("chassis")) + list(nat.get("chassis") or []), has_battery, gpu_name,
                        mobile_of(sysrow.get("PCSystemType"), nat.get("role")), nat.get("lid"), bool(nat.get("ups")))


def drive_kind(bus, media, model="", pnp="", spindle=None, form=""):
    """-> 'nvme' / 'sata_ssd' / 'sata_m2' / 'hdd' / 'emmc' / 'usb' / 'virtual' / 'other': Windows' bus and media
    type (number or text), the device path, the spindle speed and the name (hw_ident.drive_kind)."""
    from lmonitor.hardware.hw_ident import drive_kind as dk
    return dk(bus, media, model, pnp, spindle, form)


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


def _axis(t):
    """The middle line of a layout: the middle of its case. Both sides are measured from here."""
    return t["case"][0] + t["case"][2] / 2


def _mirror(t):
    """A layout flipped left to right around its middle line."""
    import copy
    t, both = copy.deepcopy(t), 2 * _axis(t)
    for k in ("cpu", "gpu", "battery"):
        if k in t:
            x, y, w, h = t[k][:4]
            t[k] = [both - x - w, y] + t[k][2:]
    for k in ("fins", "side_fins", "feet"):
        t[k] = [[both - r[0] - r[2], r[1], r[2], r[3]] for r in t.get(k, [])]
    t["fans"] = [[both - f[0], f[1], f[2]] for f in t.get("fans", [])]
    t["board"] = [[both - p[0], p[1]] for p in t.get("board", [])]
    if "vents" in t:
        t["vents"] = [both - t["vents"][1], both - t["vents"][0]]
    for k in ("ram", "m2"):                     # a 110 / 100 wide row of slots
        if k in t:
            t[k] = [both - t[k][0] - (110 if k == "ram" else 100), t[k][1]]
    flip = lambda d: re.sub(r"(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", lambda m: "%g,%s" % (both - float(m.group(1)), m.group(2)), d)
    for k in ("pipes", "pipes_igpu", "air"):
        t[k] = [flip(x) for x in t.get(k, [])]
    return t


COOLING = ("fans", "fins", "side_fins", "pipes", "pipes_igpu", "air")


def _even(t):
    """The whole layout of one that is written as its left half: the cooling again on the right as its mirror image, and the
    chips (they keep their own sizes) moved as one group onto the middle line."""
    right = _mirror(t)
    out = dict(t, **{k: t.get(k, []) + right[k] for k in COOLING})
    c, g = t["cpu"], t["gpu"]
    move = _axis(t) - (min(c[0], g[0]) + max(c[0] + c[2], g[0] + g[2])) / 2
    out.update(cpu=[c[0] + move] + c[1:], gpu=[g[0] + move] + g[1:])
    return out


def _template(lap, key):
    t = lap.get(key)
    if t and t.get("mirror"):
        base = _mirror(lap[t["mirror"]])
        base["name"] = t.get("name", base.get("name"))
        return base
    return _even(t) if t and t.get("even") else t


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
    'reported' - not recognised (or the family's fan count differs from what the PC itself reports),
                 the PC reports its fans: the neutral drawing (parts only), the fan count in the labels;
    'estimate' - not recognised and nothing reported: the neutral drawing.
    1.40.2: no made-up coolers any more - a family is drawn only from its own teardown photos.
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
        # 1.41.0: only MORE fans than the family has means it is another cooler. Fewer is common: many
        # laptops show Windows the speed of one fan only (an ASUS TUF F15 FX507ZC4 reported 1 of its 2
        # and got the neutral drawing)
        if fans and fans > n and fans in by_count:
            key, level = "neutral", "reported"
    else:
        # 1.40.2: a model that is not in the list gets no made-up cooler (it looked like another
        # laptop's): only its detected parts, side by side ("neutral"); the fan count it reports is
        # still said in the labels
        key, level = "neutral", ("reported" if fans in by_count else "estimate")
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


def load_looks():
    try:
        with open(LOOKS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def gpu_look(name, pnp="", spec=None, reported=None, looks=None):
    """How this desktop card is drawn. Its maker is written in the PCI id (SUBSYS_<card><maker>), sometimes the very model too.
    reported: the fans the driver counts; one of its fans can stand for two real ones, so it only ever adds.
    -> {style, tone, accent, fans, length, holes, maker, name, sure}: sure = "model" (this very card), "maker" (how this
    maker's cards of the series usually look) or "general" (nothing says)."""
    looks = load_looks() if looks is None else looks
    spec, low = spec or {}, (name or "").lower()
    out = {"style": "gaming", "tone": "dark", "accent": "", "fans": spec.get("fans") or 2, "length": spec.get("length") or 300,
           "holes": False, "maker": "", "name": "", "sure": "general"}
    m = re.search(r"SUBSYS_([0-9A-F]{4})([0-9A-F]{4})", (pnp or "").upper())
    if m:
        out["maker"] = looks.get("makers", {}).get(m.group(2), "")
    big = re.search(looks.get("big") or "$^", low) is not None
    for row in looks.get("looks", []):
        if "ids" in row:
            if not m or m.group(2) + m.group(1) not in row["ids"]:
                continue
        elif not out["maker"] or row.get("maker") != out["maker"] or not re.search(row.get("cards") or "", low):
            continue
        else:                                   # a maker's usual cards: three fans on the strong ones
            out.update(fans=3 if big else min(2, out["fans"]), length=max(out["length"], 300) if big else min(out["length"], 250))
        if row.get("fans") and "length" not in row:
            out["length"] = spec.get("length") or 267       # the chip maker's own card: the size in gpu_specs.json
        out.update({k: v for k, v in row.items() if k in out and k != "maker"})
        out["sure"] = "model" if "ids" in row else "maker"
        break
    if reported and reported > out["fans"]:
        out["fans"] = min(3, reported)
        if out["style"] == "blower":            # more fans than a blower has: another cooler
            out.update(style="gaming", name="", sure="general")
    return out


# ---------------------------------------------------------------- Windows inventory
# 1.40.4: no Win32_Processor any more (it measures the load first: a second here, several on older
# PCs); the CPU's name comes from the sensor library / the registry, the cores from psutil.
SCRIPT = (
    "$o=@{};"
    "$o.chassis=@((Get-CimInstance Win32_SystemEnclosure -EA SilentlyContinue).ChassisTypes);"
    "$o.ram=@(Get-CimInstance Win32_PhysicalMemory -EA SilentlyContinue | Select-Object Capacity,"
    "ConfiguredClockSpeed,Speed,DeviceLocator,BankLabel,FormFactor,SMBIOSMemoryType,Manufacturer,PartNumber);"
    "$o.slots=@((Get-CimInstance Win32_PhysicalMemoryArray -EA SilentlyContinue).MemoryDevices);"
    "$o.cycles=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryCycleCount -EA SilentlyContinue).CycleCount);"
    "$o.sys=@(Get-CimInstance Win32_ComputerSystem -EA SilentlyContinue | Select-Object Manufacturer,Model,SystemFamily,SystemSKUNumber,PCSystemType);"
    "$o.prod=@(Get-CimInstance Win32_ComputerSystemProduct -EA SilentlyContinue | Select-Object Name,Version);"
    "$o.board=@(Get-CimInstance Win32_BaseBoard -EA SilentlyContinue | Select-Object Manufacturer,Product);"
    "$o.acpifans=@(Get-CimInstance Win32_PnPEntity -EA SilentlyContinue | Where-Object { $_.PNPDeviceID -like 'ACPI\\PNP0C0B*' }).Count;"
    "$o | ConvertTo-Json -Compress -Depth 4")


def inventory(timeout=25):
    """Windows' inventory (WMI). "ok": it answered; "native": native_signals(). When WMI does not
    answer in time (old / busy PCs), the maker, model and board come from the registry instead."""
    d = {}
    try:
        from lmonitor.engine import powershell
        d = json.loads(powershell(SCRIPT, timeout) or "{}")
        d = d if isinstance(d, dict) else {}
    except Exception as e:
        try:
            from lmonitor.engine import Logger
            Logger.note("your pc", "Windows' inventory did not answer (%s)" % type(e).__name__)
        except Exception:
            pass
        d = {}
    d["ok"] = bool(d)
    d["native"] = native_signals()
    if not d.get("sys"):
        from lmonitor.hardware.intro_info import _reg
        b = _reg(r"HARDWARE\DESCRIPTION\System\BIOS", ("SystemManufacturer", "SystemProductName", "SystemFamily",
                                                          "BaseBoardManufacturer", "BaseBoardProduct"))
        if any(b.values()):
            d["sys"] = [{"Manufacturer": b.get("SystemManufacturer"), "Model": b.get("SystemProductName"),
                         "SystemFamily": b.get("SystemFamily")}]
            d.setdefault("board", [{"Manufacturer": b.get("BaseBoardManufacturer"), "Product": b.get("BaseBoardProduct")}])
    return d


def _cpu_registry():
    try:
        from lmonitor.hardware.intro_info import _reg
        return str(_reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", ("ProcessorNameString",)).get("ProcessorNameString") or "").replace("(R)", "").replace("(TM)", "")
    except Exception:
        return ""


JUNK = ("", "to be filled by o.e.m.", "default string", "system product name", "system manufacturer", "system version", "not applicable", "none")


def named(x):
    """A name the maker left empty ("System Product Name") is no name."""
    x = str(x or "").strip()
    return "" if x.lower() in JUNK else x


def model_label(maker, model, version="", family="", board=""):
    """The laptop's model as the firmware names it, for a person to read and send (1.40.4: shown
    under the plain drawing of a model that is not in the list). Lenovo's model is a number (82JU)
    and its name is the version; HP and Dell put the name in the model."""
    maker, model, version, family, board = (str(x or "").strip() for x in (maker, model, version, family, board))
    junk = ("", "to be filled by o.e.m.", "default string", "system product name", "not applicable", "none", "x")
    parts = [maker] if maker.lower() not in junk else []
    for x in (model, version):
        if re.fullmatch(r"(rev\.?\s*|v)?[\d.]+", x, re.I):
            continue                                # "1.0": a version number, not a name
        if x.lower() not in junk and not any(x.lower() in p.lower() for p in parts):
            parts.append(x)
    if len(parts) < 2 and family.lower() not in junk and family.lower() not in " ".join(parts).lower():
        parts.append(family)
    text = " · ".join(parts)
    if board and board.lower() not in junk and board.lower() not in text.lower():
        text += " (board %s)" % board
    return text


def _list(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


# ---------------------------------------------------------------- the layout
def build(inv, info=None, host=None, gpu=None, battery=None):
    """inv: inventory() result. info: SystemInfo (drives, battery capacity). host / gpu: the
    sensor readers. -> the layout dictionary (plain data)."""
    cpu_rows = _list(inv.get("cpu"))
    c0 = cpu_rows[0] if cpu_rows else {}
    cname = (getattr(host, "cpu_name_raw", "") or str(c0.get("Name") or "")
             or (getattr(info, "cpu_registry", "") if info is not None else "") or _cpu_registry()).strip()
    cores = c0.get("NumberOfCores") or psutil.cpu_count(logical=False)
    threads = c0.get("NumberOfLogicalProcessors") or psutil.cpu_count()
    brand, model = cpu_brand(cname)
    split = core_split(cname, cores, threads)

    # the graphics card: every display adapter Windows lists (old cards too, where the sensor
    # library reads nothing), classified by PCI vendor + each generation's integrated parts +
    # DXGI video memory; the discrete one is the card - not the first one listed (hw_ident)
    from lmonitor.hardware import hw_ident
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
    kind = kind_of(inv, bat is not None, gname)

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
        k = drive_kind(d.get("bus"), d.get("media"), d.get("name", ""), d.get("pnp", ""), d.get("spindle"), d.get("form") or "")
        if k in ("usb", "virtual"):
            continue                    # a USB stick / a virtual disk is not inside the PC
        size = d.get("size")
        drives.append({"id": str(d.get("id")), "model": d.get("name") or "", "kind": k, "form": d.get("form") or "",
                       "media": str(d.get("media") or "") if str(d.get("media") or "") in ("SSD", "HDD") else "",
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
    look = gpu_look(gname, main.get("pnp") if main else "", spec, fans) if spec is not None else None
    layout = {
        "ready": True, "kind": kind,
        "cpu": {"name": cname, "brand": brand, "model": model, "cores": cores, "threads": threads,
                "p_cores": split[0] if split else None, "e_cores": split[1] if split else None},
        "gpu": {"name": gname, "discrete": discrete, "fans": fans, "spec": spec, "look": look,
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
    layout["system"] = {"maker": named(sysrow.get("Manufacturer")), "model": named(model) or named(brow.get("Product")), "family": named(family),
                        "version": version, "sku": sku,
                        "board": named(brow.get("Product")), "fans_reported": asus_fans,
                        "label": model_label(sysrow.get("Manufacturer"), model, version, family, brow.get("Product"))}
    layout["chassis"] = ({"key": key, "laptop": tpl, "level": level, "family": fam_name, "fans_reported": asus_fans}
                         if kind == "laptop" and tpl
                         else {"key": size, "desktop": dtab.get(size)} if kind == "desktop" else None)
    # the power supply: only what the firmware itself describes (SMBIOS type 39); a power supply
    # that reports itself over USB is read live (backend: "psu"). Nothing else can identify one.
    try:
        psus = hw_ident.smbios_psus() if kind == "desktop" else []
    except Exception:
        psus = []
    layout["psu"] = psus[0] if psus else None
    layout["summary"] = summary(layout)
    return layout


def summary(L):
    """'Laptop · Core i7-12700H · RTX 4070 Laptop · 2 × 8 GB'"""
    parts = [{"laptop": "Laptop", "desktop": "Desktop PC"}.get(L["kind"], "Computer")]
    c = L["cpu"]
    if c["brand"] and c["model"]:
        parts.append(("Ryzen " if c["brand"] == "RYZEN" else "Core ") + c["model"])
    elif c["name"]:
        parts.append(c["name"])
    g = L["gpu"]
    if g["discrete"] and g["name"]:
        parts.append(re.sub(r"(?i)^(nvidia|amd|intel)\s+(geforce\s+)?", "", g["name"]).replace(" GPU", ""))
    elif not g["discrete"]:
        parts.append("Built-in graphics")
    st = L["ram"]["sticks"]
    if st and all(s["gb"] == st[0]["gb"] for s in st) and st[0]["gb"]:
        parts.append("%d × %d GB" % (len(st), st[0]["gb"]))
    elif L["ram"]["total_gb"]:
        parts.append("%d GB" % L["ram"]["total_gb"])
    if len(L["drives"]) > 1:
        parts.append("%d drives" % len(L["drives"]))
    return " · ".join(parts)


if __name__ == "__main__":          # python -m lmonitor.hardware.hardware_layout : print what this PC has
    print(json.dumps(build(inventory()), indent=2))
