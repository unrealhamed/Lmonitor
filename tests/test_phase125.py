"""1.44.0: a user's error report (2026-12-28): text under a startup entry, a slow PowerShell, the same offer again and again."""
import os, subprocess, sys, tempfile, winreg
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from lmonitor.engine import optimizer as O, diag as D, base as B, reports as R
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)

SM = O.StartupManager
real_get, real_names = O.Reg.get, O.Reg.names
O.Reg.names = classmethod(lambda c, h, p: [("Text", "a.exe"), ("Empty", "b.exe"), ("Number", "c.exe"), ("Off", "d.exe"), ("On", "e.exe")] if h == "HKCU" else [])
VAL = {"Text": ("", winreg.REG_SZ), "Empty": (None, winreg.REG_BINARY), "Number": (3, winreg.REG_DWORD),
       "Off": (b"\x03" + bytes(11), winreg.REG_BINARY), "On": (b"\x02" + bytes(11), winreg.REG_BINARY)}
O.Reg.get = classmethod(lambda c, h, p, n: VAL.get(n))
try:
    got = {i["name"]: i["enabled"] for i in D.DiagCollector.startup() if i["name"] in VAL}
except Exception as e:
    got = repr(e)
O.Reg.get, O.Reg.names = real_get, real_names
print("      ", got)
chk("a startup entry with text in it does not take the list away", got == {"Text": True, "Empty": True, "Number": True, "Off": False, "On": True})

p = D.DiagCollector.power()
_pw = lambda energy, plugged, guid="6fecc5ae-f350-48a5-b669-b472cb895ccf": D.DiagAnalyzer.power({"power": {"guid": guid, "name": "Turbo", "energy": energy}, "battery": {"present": True, "plugged": plugged}})[0]
chk("Energy saver with the charger in: said, also over the maker's own power mode", _pw(True, True)["sev"] == "notice" and "Energy saver" in _pw(True, True)["title"] and _pw(True, True)["open"] == "ms-settings:powersleep")
chk("... not on the battery, not when it is off or not known", [_pw(e, pl)["sev"] for e, pl in ((True, False), (False, True), (None, True))] == ["info"] * 3)
chk("... Windows answers or says it does not know", O.WinApi.energy_saver() in (True, False, None))
chk("the power plan is read without PowerShell", bool(p and p["guid"]))

tmp = tempfile.mkdtemp()
B.Paths.CFG_DIR, B.Paths.LOG_FILE = tmp, os.path.join(tmp, "error.log")
read = lambda n: open(os.path.join(tmp, n), encoding="utf-8").read() if os.path.exists(os.path.join(tmp, n)) else ""
class Slow(D.DiagCollector):
    startup = power = battery = disks = events = gpu_drivers = problem_devices = settings = memory = staticmethod(lambda: None)
    @staticmethod
    def services(): raise subprocess.TimeoutExpired(["C:/x/powershell.exe"], 15)
f = Slow.collect(); Slow.collect()
chk("a slow Windows is a line in startup.log, once, and no error", read("error.log") == "" and read("startup.log").count("did not answer") == 1)
chk("... and the page says it in plain words", f["errors"] == {"services": "Windows did not answer in time"})

er = R.ErrorReport(B.Paths.LOG_FILE)
def log(when, where, text):
    with open(B.Paths.LOG_FILE, "a", encoding="utf-8") as h: h.write("[%s] %s\n%s\n" % (when, where, text))
log("2026-12-01 10:00:00", "a", "one\n"); n1 = er.size()
log("2026-12-02 10:00:00", "a", "one\n"); n2 = er.size()
chk("the same error again is not offered again", er.only_known(n1))
chk("... unless the copy installed before wrote the first one", not er.only_known(n1, "2026-12-01 20:00:00"))
log("2026-12-03 10:00:00", "b", "two\n")
chk("another error is offered", not er.only_known(n1) and not er.only_known(n2))
chk("nothing answered yet: offered", not er.only_known(0))
print("FAILED" if bad else "all ok"); sys.exit(bool(bad))
