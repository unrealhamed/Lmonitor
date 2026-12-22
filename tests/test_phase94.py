"""1.41.1, real drive types: what Windows / the drive says -> kind -> the part of the drawing, its label and its detail picture.
This PC has only an NVMe drive, so the others are made-up answers in the form the drivers give them."""
import json, os as _os, struct, sys
sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from types import SimpleNamespace as NS
from lmonitor.hardware import disks_native as D, hw_ident as H, hardware_layout as L
from lmonitor.engine import SystemInfo
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
Q = ("lmonitor", "qt", "qml")
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL " + name)
def read(*p):
    with open(_os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()

# ---- the drive's own page (IDENTIFY DEVICE)
def identify(rate, form):
    w = [0] * 256; w[217] = rate; w[168] = form
    return struct.pack("<II", 48, 48) + struct.pack("<10I", 2, 1, 0, 0, 40, 512, 0, 0, 0, 0) + struct.pack("<256H", *w)
chk("identify: 2.5 inch SSD", D.parse_identify(identify(1, 3)) == ("2.5", 0))
chk("identify: M.2 SATA stick", D.parse_identify(identify(1, 7)) == ("M.2", 0))
chk("identify: 3.5 inch 7200 rpm", D.parse_identify(identify(7200, 2)) == ("3.5", 7200))
chk("identify: nothing said", D.parse_identify(identify(0, 0)) == ("", None) and D.parse_identify(b"") == ("", None) and D.parse_identify(None) == ("", None))
chk("identify: an empty page or a short answer is no answer", D.parse_identify(b"\0" * 560) == ("", None) and D.parse_identify(identify(1, 3)[:200]) == ("", None))

# ---- the kind
K = [("SATA", "SSD", "Samsung SSD 870 EVO 1TB", 0, "2.5", "sata_ssd"), ("SATA", "SSD", "Any SSD", None, "", "sata_ssd"),
     ("SATA", "SSD", "Any SSD", 0, "M.2", "sata_m2"), ("SATA", "SSD", "WDC WDS500G2B0B-00YS70", None, "", "sata_m2"),
     ("SATA", "SSD", "Samsung SSD 860 EVO M.2 500GB", None, "", "sata_m2"), ("SATA", "SSD", "Any", 0, "mSATA", "sata_m2"),
     ("SATA", "SSD", "Samsung SSD 860 EVO M.2 500GB", 0, "2.5", "sata_ssd"),          # the drive's own word wins over the name
     ("SATA", "HDD", "ST1000LM035-1RK172", 5400, "2.5", "hdd"), ("SATA", "", "WDC WD10EZEX", 7200, "3.5", "hdd"),
     ("NVMe", "SSD", "WD PC SN560 SDDPNQE-1T00-1002", None, "", "nvme"),
     ("RAID", "SSD", "Some Unknown Disk", 0, "", "other"), ("RAID", "SSD", "Some Unknown Disk", 0, "2.5", "sata_ssd"),
     ("RAID", "SSD", "CT500MX500SSD1", 0, "", "sata_ssd"), ("ATA", "", "Generic Disk", None, "", "other")]
for bus, media, model, sp, form, want in K:
    got = H.drive_kind(bus, media, model, "", sp, form); chk("%s %s %s -> %s (%s)" % (bus, model, form, want, got), got == want)
chk("a SATA drive is never NVMe because of its name", H.drive_kind("SATA", "SSD", "Fast NVMe-like SSD", "", 0) != "nvme")

# ---- through the layout the page gets
disks = [{"id": "0", "name": "ST1000LM035-1RK172", "bus": "SATA", "media": "HDD", "size": 1e12, "spindle": 5400, "form": "2.5", "pnp": ""},
         {"id": "1", "name": "Samsung SSD 870 EVO", "bus": "SATA", "media": "SSD", "size": 5e11, "spindle": 0, "form": "2.5", "pnp": ""},
         {"id": "2", "name": "WDC WDS500G2B0B", "bus": "SATA", "media": "SSD", "size": 5e11, "spindle": 0, "form": "M.2", "pnp": ""},
         {"id": "3", "name": "Samsung SSD 980", "bus": "NVMe", "media": "SSD", "size": 1e12, "spindle": None, "pnp": ""},
         {"id": "4", "name": "Generic Disk", "bus": "RAID", "media": "SSD", "size": 1e12, "spindle": None, "pnp": ""}]
info = NS(disks=disks, letter_disk={"D": "0", "C": "1", "E": "2", "F": "3"}, battery_wmi=None, gpu_adapters=[], cpu_registry="")
inv = {"chassis": [10], "ram": [], "sys": [{"Manufacturer": "HP", "Model": "x", "SystemFamily": ""}], "prod": [], "board": []}
lay = L.build(inv, info, battery=True); by = {d["id"]: d for d in lay["drives"]}
chk("layout: every drive its own kind", [by[str(i)]["kind"] for i in range(5)] == ["hdd", "sata_ssd", "sata_m2", "nvme", "other"])
chk("overlay / reports label", [SystemInfo.disk_kind(d) for d in disks] == ["HDD", "SSD", "SSD", "NVMe SSD", "SSD"])

# ---- the page's one rule (fmt.js)
from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtQml import QQmlEngine, QQmlComponent
app = QCoreApplication.instance() or QCoreApplication([])
en = QQmlEngine(); c = QQmlComponent(en)
c.setData(b"""import QtQml
import "yourpc/fmt.js" as F
QtObject { property string src: ""
  readonly property var hw: src ? JSON.parse(src) : ({})
  readonly property string out: JSON.stringify({first: F.driveList(hw).map(function (d) { return d.id }), part: F.driveList(hw).map(F.drivePart), label: F.driveList(hw).map(function (d) { return F.driveLabel(d.kind) }),
    type: F.driveList(hw).map(F.driveType), of: ["nvme", "m2sata", "ssd", "hdd", "drive"].map(function (p) { return F.driveOf(hw, p).id })}) }""", QUrl.fromLocalFile(_os.path.join(ROOT, *Q, "x.qml")))
o = c.create()
if o is None: print(c.errorString())
o.setProperty("src", json.dumps(lay)); r = json.loads(o.property("out"))
i = {d: n for n, d in enumerate(r["first"])}
chk("the system drive comes first", r["first"][0] == "1" and len(r["first"]) == 5)
get = lambda k: [r[k][i[str(n)]] for n in range(5)]
chk("part of the drawing", get("part") == ["hdd", "ssd", "m2sata", "nvme", "drive"])
chk("callout titles", get("label") == ["HDD", "SATA SSD", "SATA M.2", "NVMe", "Drive"])
chk("full names: solid but unknown bus = SSD, no more", get("type") == ["Hard drive", "SATA SSD", "M.2 SATA SSD", "NVMe SSD", "SSD"])
chk("each detail picture gets its own drive", r["of"] == ["3", "2", "1", "0", "4"])

yp, dh, ls, fa = read(*Q, "yourpc", "YourPcPage.qml"), read(*Q, "yourpc", "DetailHost.qml"), read(*Q, "yourpc", "LaptopScene.qml"), read(*Q, "Lmonitor", "fa.js")
for part, f in (("nvme", "NvmeBoard"), ("m2sata", "NvmeBoard"), ("ssd", "SataBoard"), ("hdd", "HddPlatter"), ("drive", "DriveBox")):
    chk("laptop and desktop open %s for %s" % (f, part), yp.count('%s: "%s"' % (part, f)) == 2 and '"%s"' % f in dh and _os.path.exists(_os.path.join(ROOT, *Q, "yourpc", "details", f + ".qml")))
chk("the laptop's drive label opens the drive's own part", "key: sc.drivePart; tone: Tokens.ypWarm;" in ls and '["nvme", sc.driveR' not in ls)
chk("the platter turns only with the page's clock (still with reduced motion)", "function onStepped" in read(*Q, "yourpc", "details", "HddPlatter.qml"))
chk("Persian texts", all('"%s":' % t in fa for t in ("SATA M.2", "M.2 SATA SSD", "Other drives", "Windows does not say what kind of drive this is", "Drive", "SATA SSD", "Hard drive")))
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
