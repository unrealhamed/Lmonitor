"""1.41.0 phase 4 - community laptop maps and the one-click error report.
- tools/validate_chassis.py checks lmonitor/data/chassis.json (run here, and by anyone adding a family):
  the real file passes, broken copies are caught
- docs/CONTRIBUTING_LAPTOP_MAPS.md (English + Persian), an issue template and a pull request template;
  "Ask for this drawing" links to the guide
- a new error.log entry is offered as a report: the whole text is shown first (no user / PC name,
  e-mail or folder in it), only a click opens a prefilled GitHub issue; nothing is sent by Lmonitor;
  Settings can turn the offer off; older errors are never offered after an update"""
import io, json, os as _os, re, sys, tempfile
from copy import deepcopy
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tools"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import validate_chassis as V
import lmonitor.engine as E

# ---- 1. the laptop maps validator
data = json.loads(read("lmonitor", "data", "chassis.json"))
chk("the real chassis.json passes", V.check(data) == [])
chk("the command line says 0 problems", V.main(["x"]) == 0)
def broken(fn):
    d = deepcopy(data); fn(d); return V.check(d)
lap = [k for k in data["laptop"] if not k.startswith("_") and k not in V.GENERIC][0]
chk("a fan outside the case is caught", broken(lambda d: d["laptop"][lap]["fans"].append([900, 100, 50])))
chk("a changed case frame is caught", broken(lambda d: d["laptop"][lap].__setitem__("case", [0, 0, 600, 400, 20])))
chk("a missing part is caught", broken(lambda d: d["laptop"][lap].pop("cpu")))
chk("a bad pipe path is caught", broken(lambda d: d["laptop"][lap]["pipes"].append("draw a line please")))
chk("a family without its source is caught", broken(lambda d: d["laptop"][lap].pop("_pipes", None) or d["laptop"][lap].__setitem__("_pipes", "")))
chk("a rule pointing at a missing layout is caught", broken(lambda d: d["models"]["list"].append({"all": ["x"], "layout": "nope", "name": "X"})))
chk("a rule matching every laptop is caught", broken(lambda d: d["models"]["list"].append({"layout": lap, "name": "X"})))
chk("uppercase words are caught", broken(lambda d: d["models"]["list"].append({"all": ["Acer"], "layout": lap, "name": "X"})))
chk("a duplicate rule is caught", broken(lambda d: d["models"]["list"].append(deepcopy(d["models"]["list"][0]))))
chk("a mirror to nothing is caught", broken(lambda d: d["laptop"].__setitem__("x-left", {"mirror": "nope"})))
chk("a bad key name is caught", broken(lambda d: d["laptop"].__setitem__("Bad Key", deepcopy(d["laptop"][lap]))))

# ---- 2. the guide and the templates
g = read("docs", "CONTRIBUTING_LAPTOP_MAPS.md")
chk("guide in English and Persian", "## English" in g and "## فارسی" in g and 'dir="rtl"' in g)
chk("guide: the file, the validator, the picture, the source rule",
    all(k in g for k in ("lmonitor/data/chassis.json", "python tools/validate_chassis.py", "dev.py shot laptop", "_pipes")))
chk("guide: no personal data", "serial numbers" in g and "شماره سریال" in g)
chk("issue template for a laptop drawing", _os.path.exists(_os.path.join(ROOT, ".github", "ISSUE_TEMPLATE", "laptop_map.yml"))
    and "CONTRIBUTING_LAPTOP_MAPS.md" in read(".github", "ISSUE_TEMPLATE", "laptop_map.yml"))
pr = read(".github", "PULL_REQUEST_TEMPLATE.md")
chk("pull request template asks for the source, the check and a picture", "validate_chassis.py" in pr and "Source:" in pr and "dev.py shot laptop" in pr)
br = read("lmonitor", "qt", "bridge.py")
chk("Ask for this drawing links to the guide", 'MAPS_GUIDE = "https://github.com/%s/blob/main/docs/CONTRIBUTING_LAPTOP_MAPS.md"' in br
    and "self.MAPS_GUIDE))" in br)

# ---- 3. the error report (engine)
R = E.ErrorReport
tmp = tempfile.mkdtemp()
log = _os.path.join(tmp, "error.log")
with open(log, "w", encoding="utf-8") as f:
    f.write("[2026-12-01 10:00:00] old one\nold text\n")
r = R(log)
seen = r.size()
chk("nothing new right after a look", not r.has_new(seen))
with open(log, "a", encoding="utf-8") as f:
    f.write('[2026-12-02 11:00:00] sensor read\nTraceback (most recent call last):\n'
            '  File "C:\\Users\\Sampleuser\\AppData\\Local\\Temp\\_MEI42\\lmonitor\\backend.py", line 5, in x\n'
            '  File "file:///D:/Games/Sampleuser/lmonitor/qt/qml/Main.qml:12:3"\n'
            'OSError: cannot open C:\\Users\\Sampleuser\\Documents\\notes.txt for sample@example.com on SAMPLE-PC\n')
chk("a new entry is noticed", r.has_new(seen))
chk("a log that started again (smaller) is noticed", r.has_new(seen * 100))
chk("an empty / missing log is never an error", not R(_os.path.join(tmp, "none.log")).has_new(0))
facts = {"version": "1.41.0", "windows": "Windows 11 (build 26300)", "kind": "laptop", "cpu": "Core i7", "gpu": "RTX 4070"}
b = r.body(facts, names=["Sampleuser", "SAMPLE-PC"], since=seen)
chk("only the new errors", "old text" not in b and "sensor read" in b)
chk("version, Windows, kind, chips", all(k in b for k in ("1.41.0", "Windows 11", "laptop", "Core i7", "RTX 4070")))
chk("no user name, PC name or e-mail", "Sampleuser" not in b and "SAMPLE-PC" not in b and "sample@example.com" not in b)
chk("no folders: only Lmonitor's own part or the file name", "C:\\Users" not in b and "D:/Games" not in b
    and "<...>/lmonitor/backend.py" in b and "<...>/lmonitor/qt/qml/Main.qml:12:3" in b and "<...>/notes.txt" in b)
u = r.url("unrealhamed/Lmonitor", b)
chk("a prefilled GitHub issue link", u.startswith("https://github.com/unrealhamed/Lmonitor/issues/new?labels=bug&title=Error%20report%201.41.0&body="))
big = r.body(facts, names=[]) + "\n".join("line %d" % i for i in range(3000))
chk("the link stays short enough for GitHub", len(r.url("unrealhamed/Lmonitor", "**Lmonitor:** 1\n```\n" + big)) <= R.MAX_URL)
chk("clean(): a network path", "<network path>" in R.clean(r"see \\server\share\file.txt", []))

# ---- 4. the window side: shown first, opened only by a click, never sent
be = read("lmonitor", "backend.py")
src_r = read("lmonitor", "engine", "reports.py")
er = src_r[src_r.index("class ErrorReport"):]
chk("the engine never sends anything", not re.search(r"urlopen|requests\.|http\.client|socket", er))
chk("the worker thread only looks at the size, every 15 s", "ERR_EVERY = 15.0" in be and "self.error_check()" in be)
chk("older errors are not offered after an update (first look = seen)", 'if st.data.get("err_seen", -1) < 0:' in be)
chk("the report text is made on the worker thread", "self.err_body = self.error_report.body(" in be and "return self._b.err_body" in br)
chk("GitHub opens only from the button", "def errorReportOpen(self):" in br and "QDesktopServices.openUrl(QUrl(self._b.error_url()))" in br)
qml = read("lmonitor", "qt", "qml", "components", "ErrorReport.qml")
chk("the whole text is shown before anything opens", 'objectName: "errPreview"' in qml and "readOnly: true" in qml
    and "backend.errorReportOpen()" in qml and qml.index("backend.errorReportText()") < qml.index("backend.errorReportOpen()"))
chk("Not now / Copy", "backend.errorReportDismiss()" in qml and "backend.copyText(root.text); backend.errorReportDismiss()" in qml
    and "onClicked: root.reading = false" not in qml)
chk("Settings can turn the offer off", 'objectName: "errOffer"' in read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
    and '"err_new": self.err_new and bool(self.settings.data.get("err_offer", True))' in be)
S = E.Settings
chk("settings: err_offer / err_seen known and checked", S.DEFAULTS["err_offer"] is True and S.DEFAULTS["err_seen"] == -1
    and "err_offer" in S.EXTRA_KEYS and "err_seen" in S.EXTRA_KEYS)
cfg = deepcopy(S.DEFAULTS); cfg["err_offer"] = "yes"; cfg["err_seen"] = "12"
c2 = S._clean(cfg)
chk("settings: a broken value is put right silently", c2["err_offer"] is True and c2["err_seen"] == -1)

# ---- 5. Persian texts
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
need = ["Offer to report errors", "Lmonitor had an error", "See the report", "Error report", "Open on GitHub", "Not now"]
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)

# 1.41.1: an error written before this copy was installed is not offered, a later one is
from lmonitor.backend import Backend
class St(dict):
    game, base = "", {}
    def __init__(self, seen): self.data = {"err_seen": seen, "err_offer": True}; self.saved = 0
    def save(self): self.saved += 1
lg = _os.path.join(tmp, "old.log")
with open(lg, "w", encoding="utf-8") as f: f.write("[2026-12-22 10:14:14] cooling test tick\nTraceback: x\n\n")
def look(installed, seen=0):
    b = Backend.__new__(Backend); b.settings = St(seen); er = R(lg); er.installed = lambda: installed
    b.__dict__["_error_report"] = er; b.error_facts = lambda: {}
    b.error_check(now=1e9); return b
b = look("2026-12-22 12:02:00")
chk("an error from before the installation: marked as seen, no offer", not b.err_new and b.settings.data["err_seen"] == _os.path.getsize(lg) and b.settings.saved == 1)
b = look("2026-12-22 09:00:00")
chk("an error after the installation is offered", b.err_new and "cooling test tick" in b.err_body)
b.error_seen(); b._err_t = 0; b.error_check(now=2e9)
chk("... and after it was read or copied, not again", not b.err_new and b.settings.saved == 1)
chk("from source nothing is held back", look("").err_new)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
