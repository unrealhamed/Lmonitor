"""v1.29.0 (update fix) - real update scenarios over HTTP against a local server that answers like
GitHub (the API and the release downloads), and the real install script with a fake installer and a
fake Lmonitor (copies of pythonw.exe; a sitecustomize writes what ran, when and with what arguments).

Found on the real GitHub release: tag "1.29.0" (no "v") while the app built "v..." download links;
the release carried Lmonitor_Setup_1.28.2.exe (1.28.2 would install itself again and again); no
signed manifest (no update could ever be mandatory). In the app: a fixed 2 s wait before the
installer, while Lmonitor takes longer to close and the installer (AppMutex) quietly gives up in
silent mode; the installer's result was never looked at."""
import os as _os, sys, json, base64, hashlib, threading, time, shutil, subprocess, tempfile
import http.server, socketserver, urllib.request
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name, flush=True)
    else: bad += 1; print("FAIL", name, flush=True)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
from lmonitor import updater, ed25519

KEY = updater.PUBLIC_KEY
TSK = hashlib.sha256(b"phase68 test key").digest()
updater.PUBLIC_KEY = ed25519.public_key(TSK).hex()
INSTALLER = _os.urandom(200000)
STATE = {}

def sign(version, installer, data, mandatory=True, min_version=""):
    p = {"product": "Lmonitor", "version": version, "installer": installer, "size": len(data),
         "sha256": hashlib.sha256(data).hexdigest(), "mandatory": mandatory, "min_version": min_version,
         "reason_en": "test", "reason_fa": "test"}
    raw = json.dumps(p, sort_keys=True).encode()
    return {"payload": base64.b64encode(raw).decode(), "signature": base64.b64encode(ed25519.sign(TSK, raw)).decode()}

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        st, path = STATE, self.path
        if path.startswith("/repos/") and path.split("?")[0].endswith("/releases"):       # 1.43.0: the whole list, pre-releases too
            if st.get("api_status", 200) != 200:
                self.send_response(st["api_status"]); self.end_headers(); return
            body = json.dumps([st["release"]]).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        name = path.rsplit("/", 1)[-1]
        files = st.get("files", {})
        if path.startswith("/%s/releases/download/%s/" % (updater.REPO, st.get("tag", ""))) and name in files:
            data = files[name]
            self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers()
            if st.get("cut") and name.endswith(".exe"):
                self.wfile.write(data[: len(data) // 3]); self.wfile.flush()
                self.connection.shutdown(2); return
            self.wfile.write(data); return
        self.send_response(404); self.end_headers()

srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
BASE = "http://127.0.0.1:%d" % srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

def opener(req, timeout=20):
    """urlopen with GitHub's hosts sent to the local server (the updater still builds GitHub's URLs)."""
    url = req.full_url
    for host in ("https://api.github.com", "https://github.com"):
        if url.startswith(host):
            url = BASE + url[len(host):]
    return urllib.request.urlopen(urllib.request.Request(url, headers=dict(req.headers)), timeout=timeout)

def release(tag, assets):
    return {"tag_name": tag, "draft": False, "prerelease": False, "body": "notes",
            "html_url": "https://github.com/%s/releases/tag/%s" % (updater.REPO, tag),
            "assets": [{"name": n, "size": len(d), "browser_download_url":
                        "https://github.com/%s/releases/download/%s/%s" % (updater.REPO, tag, n)} for n, d in assets.items()]}

tmp = tempfile.mkdtemp(prefix="lm68_")
try:
    # ---- 1. no update / optional / mandatory
    STATE.update(tag="v1.29.0", release=release("v1.29.0", {"Lmonitor_Setup_1.29.0.exe": INSTALLER}),
                 files={"Lmonitor_Setup_1.29.0.exe": INSTALLER})
    chk("no newer release: no update (the app works normally)", updater.latest("1.29.0", opener) is None)
    STATE.update(tag="v1.30.0", release=release("v1.30.0", {"Lmonitor_Setup_1.30.0.exe": INSTALLER}),
                 files={"Lmonitor_Setup_1.30.0.exe": INSTALLER})
    i = updater.latest("1.29.0", opener)
    chk("optional update: found, not mandatory (the app stays usable)", i and i["version"] == "1.30.0" and i["mandatory"] is False)
    man = sign("1.30.0", "Lmonitor_Setup_1.30.0.exe", INSTALLER)
    STATE["files"]["lmonitor-update.json"] = json.dumps(man).encode()
    i = updater.latest("1.29.0", opener)
    chk("mandatory update: detected from the signed manifest", i and i["mandatory"] is True and i["signed"] is True)
    p = updater.download(i, tmp, opener)
    chk("mandatory: downloaded over HTTP and verified (size + SHA-256)", updater.file_matches(p, len(INSTALLER), hashlib.sha256(INSTALLER).hexdigest()))
    _os.remove(p)
    man_min = sign("1.30.0", "Lmonitor_Setup_1.30.0.exe", INSTALLER, mandatory=False, min_version="1.29.5")
    STATE["files"]["lmonitor-update.json"] = json.dumps(man_min).encode()
    chk("min_version: mandatory below it, optional from it on",
        updater.latest("1.29.0", opener)["mandatory"] is True and updater.latest("1.29.5", opener)["mandatory"] is False)
    # ---- 2. what the real release got wrong
    STATE.update(tag="1.30.0", release=release("1.30.0", {"Lmonitor_Setup_1.30.0.exe": INSTALLER}),
                 files={"Lmonitor_Setup_1.30.0.exe": INSTALLER, "lmonitor-update.json": json.dumps(man).encode()})
    i = updater.latest("1.29.0", opener)
    chk("tag without 'v' (like the real release): the link uses the real tag", i and "/download/1.30.0/" in i["url"])
    p = updater.download(i, tmp, opener)
    chk("tag without 'v': the download really works", _os.path.exists(p)); _os.remove(p)
    chk("the tag is remembered with the manifest (the link is right offline too)",
        updater.manifest_info(updater.verify_manifest(i["manifest"]), i["manifest"].get("tag"))["url"] == i["url"])
    STATE.update(tag="1.29.0", release=release("1.29.0", {"Lmonitor_Setup_1.28.2.exe": INSTALLER}),
                 files={"Lmonitor_Setup_1.28.2.exe": INSTALLER})
    chk("release 1.29.0 carrying the 1.28.2 installer (the real one): no update, no install loop",
        updater.latest("1.28.2", opener) is None)
    # ---- 3. never a false mandatory update, never a wrong file
    bad_man = dict(man, payload=base64.b64encode(base64.b64decode(man["payload"]).replace(b'"mandatory": true', b'"mandatory": false')).decode())
    STATE.update(tag="v1.30.0", release=release("v1.30.0", {"Lmonitor_Setup_1.30.0.exe": INSTALLER}),
                 files={"Lmonitor_Setup_1.30.0.exe": INSTALLER, "lmonitor-update.json": json.dumps(bad_man).encode()})
    i = updater.latest("1.29.0", opener)
    chk("tampered manifest: ignored (optional, not mandatory)", i and i["mandatory"] is False and i["signed"] is False)
    STATE["files"] = {"Lmonitor_Setup_1.30.0.exe": INSTALLER[:-1] + bytes([INSTALLER[-1] ^ 1]), "lmonitor-update.json": json.dumps(man).encode()}
    i = updater.latest("1.29.0", opener)
    try:
        updater.download(i, tmp, opener); chk("corrupted installer: rejected", False)
    except updater.UpdateError:
        chk("corrupted installer: rejected, nothing left", not _os.listdir(tmp))
    STATE["files"]["Lmonitor_Setup_1.30.0.exe"] = INSTALLER
    STATE["cut"] = True
    try:
        updater.download(i, tmp, opener); chk("interrupted download: fails", False)
    except Exception:
        chk("interrupted download: fails, nothing left", not _os.listdir(tmp))
    STATE["cut"] = False
    p = updater.download(i, tmp, opener)
    chk("retry after the interruption: works", _os.path.exists(p)); _os.remove(p)
    STATE["api_status"] = 500
    try:
        updater.latest("1.29.0", opener); chk("server error: raises (no made-up update)", False)
    except Exception:
        chk("server error: raises (no made-up update)", True)
finally:
    srv.shutdown(); srv.server_close()
try:
    updater.latest("1.29.0", opener); chk("network down: raises (no made-up update)", False)
except Exception:
    chk("network down: raises (no made-up update)", True)
updater.PUBLIC_KEY = KEY

# ---- 4. the real install script: waits for Lmonitor to exit, installs, records the result, restarts
work = tempfile.mkdtemp(prefix="lm68s_")
pyw = _os.path.join(_os.path.dirname(sys.executable), "pythonw.exe")
fake_lm = _os.path.join(work, "FakeLmonitor.exe")
fake_setup = _os.path.join(work, "Lmonitor_Setup_1.30.0.exe")
shutil.copy(pyw, fake_lm); shutil.copy(pyw, fake_setup)
for dll in ("python3.dll", "python312.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
    src = _os.path.join(_os.path.dirname(sys.executable), dll)
    if _os.path.exists(src):
        shutil.copy(src, work)
site = _os.path.join(work, "site"); _os.makedirs(site)
open(_os.path.join(site, "sitecustomize.py"), "w").write(r'''
import sys, os, time
exe = os.path.basename(sys.executable).lower()
log = os.environ.get("UPD_LOG")
if log:
    with open(log, "a") as f: f.write("%.2f %s %s\n" % (time.time(), exe, " ".join(sys.argv) or "-"))
if exe.startswith("lmonitor_setup"):
    os._exit(int(os.environ.get("UPD_RC", "0")))
if exe == "fakelmonitor.exe" and os.environ.get("UPD_HOLD"):
    time.sleep(float(os.environ["UPD_HOLD"]))
os._exit(0)
''')
def run(rc, hold):
    log = _os.path.join(work, "log_%d.txt" % rc)
    env = dict(_os.environ, PYTHONPATH=site, UPD_LOG=log, UPD_RC=str(rc), UPD_HOLD=str(hold),
               PYTHONHOME=_os.path.dirname(sys.executable))
    t0 = time.time()
    lm = subprocess.Popen([fake_lm], env=env, creationflags=0x08000000)       # "Lmonitor", closing slowly
    env2 = dict(env); env2.pop("UPD_HOLD")
    script = updater.write_install_script(fake_setup, fake_lm, lm.pid, "1.30.0", work)
    # started exactly as the app starts it (no window, detached)
    subprocess.Popen(["cmd.exe", "/c", script], env=env2, close_fds=True, creationflags=updater.START_FLAGS)
    end = time.time() + 45
    while time.time() < end:
        if _os.path.exists(_os.path.join(work, updater.RESULT)) and _os.path.exists(log) \
                and sum(1 for l in open(log) if "fakelmonitor.exe" in l) >= 2:
            break
        time.sleep(0.3)
    time.sleep(0.5)
    lines = open(log).read().splitlines() if _os.path.exists(log) else []
    return t0, lines, updater.read_install_result(work)
t0, lines, res = run(0, 4.0)
setup_t = [float(l.split()[0]) for l in lines if "lmonitor_setup" in l]
if not setup_t:
    print("log:", lines, "result:", res, "script:", open(_os.path.join(work, "install_update.cmd")).read())
chk("the installer ran only after Lmonitor had really exited (it took 4 s; the old script waited 2 s)",
    setup_t and setup_t[0] - t0 >= 4.0)
chk("the installer ran silently, with a log and 'close applications'",
    any("/SILENT" in l and "/LOG=" in l and "/CLOSEAPPLICATIONS" in l for l in lines))
chk("Lmonitor started again after installing", sum(1 for l in lines if "fakelmonitor.exe" in l) >= 2)
chk("result recorded: exit code 0, version 1.30.0", res == (0, "1.30.0"))
t0, lines, res = run(5, 0.5)
chk("a failed installer: its exit code (5) recorded, the old Lmonitor started again", res == (5, "1.30.0")
    and sum(1 for l in lines if "fakelmonitor.exe" in l) >= 2)
chk("the result is read once", updater.read_install_result(work) is None)
shutil.rmtree(work, ignore_errors=True); shutil.rmtree(tmp, ignore_errors=True)

# ---- 5. the app side
br = read("lmonitor", "qt", "bridge.py")
chk("app: starts the install script (not the fixed 2 s command line)", "updater.write_install_script(" in br and "install_command(" not in br)
chk("app: reads the install result at start (installed / failed, with setup's code)", "def _install_outcome(self)" in br
    and "self._install_outcome()" in br)
chk("app: after three unsuccessful installs the release page is offered too (no endless loop)", "MAX_TRIES = 3" in br
    and '"manual": n >= self.MAX_TRIES' in br and "def openUpdatePage(self)" in br)
mu = read("lmonitor", "qt", "qml", "components", "MandatoryUpdate.qml")
chk("update screen: the download page button and the setup code", "backend.openUpdatePage()" in mu and "mu.u.code" in mu)
chk("the release key is the real one again after the tests", updater.PUBLIC_KEY.startswith("fec67974"))
# ---- 6. the 2D maps (1.29.0 rework): accuracy and click areas
ds, ls = read("lmonitor", "qt", "qml", "yourpc", "DesktopScene.qml"), read("lmonitor", "qt", "qml", "yourpc", "LaptopScene.qml")
chk("desktop: every cooler channel (CPU / OPT / pump / AIO) is the cooler's, not a case fan",
    "function isCooler(n) { return /cpu|pump|aio|opt|liquid|water/i.test(n" in ds
    and "readonly property var caseChs: chs.filter(function (c) { return !sc.isCooler(c.name) })" in ds)
chk("desktop: the second M.2 drive is named and can be clicked", "visible: sc.nvmes.length > 1; dd: sc.nvmes[1]" in ds
    and '[sc.m2Parts[1] || "nvme", sc.m2B[0] - 4,' in ds)
chk("desktop: a label opens its own part", "can: key !== \"\"; onActivated: sc.pick(this)" in ds and "function pick(l) { sc.picked(l.key, l.px, l.py) }" in ds)
chk("laptop: memory built onto the board still gets its label", "visible: sc.slots > 0 || !!lv.ram" in ls and "RAM slots not known" in ls)
pn = read("lmonitor", "qt", "qml", "yourpc", "Panel.qml")
chk("fans panel marks the cooler's channels", 'Tr.t(" (cooler)")' in pn)
import json as _json, re as _re
for n in ("desktop_full", "desktop_none", "desktop_many", "laptop_scar", "laptop_zenbook", "laptop_unknown"):
    fx = _json.load(open(_os.path.join(ROOT, "tests", "fixtures", n + ".json"), encoding="utf-8"))
    chk("fixture %s: a simulated PC with layout + live readings" % n, fx["layout"]["kind"] in ("desktop", "laptop") and "live" in fx)
cool = lambda n: bool(_re.search(r"cpu|pump|aio|opt|liquid|water", n, _re.I))
fx = _json.load(open(_os.path.join(ROOT, "tests", "fixtures", "desktop_many.json"), encoding="utf-8"))
case = [c for c in fx["live"]["fan_channels"] if not c["dup_of"] and not cool(c["name"])]
chk("desktop_many: 4 case channels (3 turning + 1 never), pumps and the CPU fan apart",
    len(case) == 4 and sum(1 for c in case if c["confirmed"]) == 3)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
