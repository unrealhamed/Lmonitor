"""v1.28.1 - mandatory updates: a release manifest signed with Ed25519 (lmonitor/ed25519.py,
tools/sign_release.py); only a verified manifest can make an update mandatory; the installer only
runs when it matches the signed SHA-256; interrupted / wrong downloads leave nothing behind; the
window blocks everything and refusing closes Lmonitor. Also: the new logo assets and the desktop fan
channels (real count, duplicates, unreadable sensors)."""
import os as _os, sys, json, base64, hashlib, io, tempfile, subprocess, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
def exists(*p): return _os.path.exists(_os.path.join(ROOT, *p))
from lmonitor import ed25519, updater
from lmonitor.hardware import hw_ident
import lmonitor.engine as E

# ---- 1. Ed25519 (RFC 8032 test vector 1 and 2)
sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
chk("ed25519: RFC 8032 public key", ed25519.public_key(sk).hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
sig = ed25519.sign(sk, b"")
chk("ed25519: RFC 8032 signature", sig.hex().startswith("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"))
chk("ed25519: verifies", ed25519.verify(ed25519.public_key(sk), b"", sig))
chk("ed25519: other message fails", not ed25519.verify(ed25519.public_key(sk), b"x", sig))
sk2 = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
chk("ed25519: RFC 8032 vector 2", ed25519.sign(sk2, bytes([0x72])).hex().startswith("92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"))
chk("ed25519: a bad signature never raises", ed25519.verify(ed25519.public_key(sk), b"", b"\0" * 10) is False)

# ---- 2. signed manifests
TSK = hashlib.sha256(b"phase65 test key").digest()
TPK = ed25519.public_key(TSK).hex()
def manifest(**kw):
    p = {"product": "Lmonitor", "version": "9.9.9", "installer": "Lmonitor_Setup_9.9.9.exe", "size": 5,
         "sha256": hashlib.sha256(b"hello").hexdigest(), "mandatory": True, "min_version": "",
         "reason_en": "test", "reason_fa": "test"}
    p.update(kw)
    raw = json.dumps(p, sort_keys=True).encode()
    return {"payload": base64.b64encode(raw).decode(), "signature": base64.b64encode(ed25519.sign(TSK, raw)).decode()}
doc = manifest()
chk("manifest: good signature verifies", updater.verify_manifest(doc, TPK) is not None)
chk("manifest: the shipped release key does not accept a test-key manifest", updater.verify_manifest(doc) is None)
bad_doc = dict(doc, payload=base64.b64encode(base64.b64decode(doc["payload"]).replace(b"9.9.9", b"9.9.8")).decode())
chk("manifest: tampered payload is refused", updater.verify_manifest(bad_doc, TPK) is None)
chk("manifest: wrong key is refused", updater.verify_manifest(doc, ed25519.public_key(sk).hex()) is None)
chk("manifest: garbage is refused", updater.verify_manifest({"payload": "!!", "signature": "x"}, TPK) is None
    and updater.verify_manifest({}, TPK) is None and updater.verify_manifest(None, TPK) is None)
chk("manifest: an odd installer name is refused", updater.verify_manifest(manifest(installer="..\\evil.exe"), TPK) is None)
chk("manifest: a non-Lmonitor product is refused", updater.verify_manifest(manifest(product="Other"), TPK) is None)
chk("release key: 32-byte hex", len(bytes.fromhex(updater.PUBLIC_KEY)) == 32)

# ---- 3. mandatory or not
m = updater.verify_manifest(doc, TPK)
chk("mandatory: newer + mandatory", updater.is_mandatory(m, "1.28.1"))
chk("mandatory: never for the same version (no update loop)", not updater.is_mandatory(m, "9.9.9"))
chk("mandatory: never for a newer version", not updater.is_mandatory(m, "10.0"))
m2 = updater.verify_manifest(manifest(mandatory=False, min_version="1.28.5"), TPK)
chk("mandatory: below min_version", updater.is_mandatory(m2, "1.28.1"))
chk("mandatory: at / above min_version it is optional", not updater.is_mandatory(m2, "1.28.5") and not updater.is_mandatory(m2, "2.0"))
m3 = updater.verify_manifest(manifest(mandatory=False), TPK)
chk("mandatory: optional manifest", not updater.is_mandatory(m3, "1.28.1"))

# ---- 4. latest(): network replies faked (no real network)
class R(io.BytesIO):
    def __init__(self, data, url="https://api.github.com/x"): super().__init__(data); self.url = url
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
    def geturl(self): return self.url
REL = {"tag_name": "v9.9.9", "html_url": "https://github.com/unrealhamed/Lmonitor/releases/tag/v9.9.9", "body": "notes",
       "assets": [{"name": "Lmonitor_Setup_9.9.9.exe", "size": 5,
                   "browser_download_url": "https://github.com/unrealhamed/Lmonitor/releases/download/v9.9.9/Lmonitor_Setup_9.9.9.exe"}]}
def opener_for(man):
    def op(req, timeout=20):
        u = req.full_url if hasattr(req, "full_url") else req
        if u.endswith(updater.MANIFEST):
            if man is None: raise OSError("404")
            return R(json.dumps(man).encode(), u)
        return R(json.dumps(REL).encode(), u)
    return op
key = updater.PUBLIC_KEY
updater.PUBLIC_KEY = TPK
try:
    i = updater.latest("1.28.1", opener_for(doc))
    chk("latest: a signed mandatory release is mandatory", bool(i) and i["mandatory"] is True and i["signed"] is True and i["sha256"] == hashlib.sha256(b"hello").hexdigest())
    i = updater.latest("1.28.1", opener_for(None))
    chk("latest: no manifest -> optional (never a false block)", bool(i) and i["mandatory"] is False and i["signed"] is False)
    i = updater.latest("1.28.1", opener_for(bad_doc))
    chk("latest: tampered manifest -> optional", bool(i) and i["mandatory"] is False)
    i = updater.latest("1.28.1", opener_for(manifest(version="9.9.10")))
    chk("latest: manifest for another version is ignored", bool(i) and i["mandatory"] is False)
    chk("latest: same version -> nothing", updater.latest("9.9.9", opener_for(doc)) is None)
    def down(req, timeout=20): raise OSError("network down")
    try:
        updater.latest("1.28.1", down); chk("latest: network failure raises (the caller does not block on it)", False)
    except Exception:
        chk("latest: network failure raises (the caller does not block on it)", True)
finally:
    updater.PUBLIC_KEY = key

# ---- 5. download / verify / interrupted
tmp = tempfile.mkdtemp(prefix="lm65_")
info = updater.manifest_info(m); info.update(mandatory=True, signed=True)
seen = []
p = updater.download(info, tmp, opener=lambda req, timeout=60: R(b"hello", info["url"]), progress=lambda d, t: seen.append((d, t)))
chk("download: good file saved", _os.path.exists(p) and open(p, "rb").read() == b"hello")
chk("download: progress reported", seen and seen[-1] == (5, 5))
chk("file_matches: right file", updater.file_matches(p, 5, info["sha256"]))
open(p, "wb").write(b"hellX")
chk("file_matches: changed file refused (checked again before it runs)", not updater.file_matches(p, 5, info["sha256"]))
chk("file_matches: missing file", not updater.file_matches(p + ".no", 5, info["sha256"]))
_os.remove(p)
def fails(data_or_exc):
    try:
        updater.download(info, tmp, opener=lambda req, timeout=60: data_or_exc() if callable(data_or_exc) else R(data_or_exc, info["url"]))
        return False
    except Exception:
        return not _os.path.exists(_os.path.join(tmp, info["name"])) and not _os.path.exists(_os.path.join(tmp, info["name"] + ".part"))
class Cut(R):
    def read(self, n=-1):
        if self.tell() >= 2: raise ConnectionResetError("dropped")
        return super().read(2)
chk("download: wrong bytes -> error, nothing left", fails(b"hellX"))
chk("download: larger than signed -> error, nothing left", fails(b"hello world"))
chk("download: interrupted -> error, nothing left", fails(lambda: Cut(b"hello", info["url"])))
try:
    updater.download(dict(info, signed=False), tmp, opener=lambda r, timeout=60: R(b"hello", info["url"]))
    chk("download: unsigned mandatory raises", False)
except updater.UpdateError:
    chk("download: unsigned mandatory raises", True)

# ---- 6. install chain: wait -> silent setup -> start Lmonitor again (dummy setup)
mark = _os.path.join(tmp, "ran.txt")
setup = _os.path.join(tmp, "Lmonitor_Setup_9.9.9.bat")
open(setup, "w").write('@echo %%* > "%s"\n' % mark)
cmd = updater.install_command(setup, _os.path.join(tmp, "nothing.exe"))
chk("install command: waits, runs silently, restarts", cmd.startswith("ping -n 3") and "/SILENT" in cmd and "/NORESTART" in cmd and cmd.rstrip().endswith('start "" "%s"' % _os.path.join(tmp, "nothing.exe")))
subprocess.run('cmd /c "%s"' % cmd.replace(' & start "" "%s"' % _os.path.join(tmp, "nothing.exe"), ""), creationflags=0x08000000, timeout=30)
chk("install command: the setup ran with the silent switches", _os.path.exists(mark) and "/SILENT" in open(mark).read())

# ---- 7. the app side
br, qml, mainq, app, ov = read("lmonitor", "qt", "bridge.py"), read("lmonitor", "qt", "qml", "components", "MandatoryUpdate.qml"), \
    read("lmonitor", "qt", "qml", "Main.qml"), read("lmonitor", "qt", "app.py"), read("lmonitor", "qt", "overlay.py")
chk("bridge: file checked again right before it runs", "file_matches(d[\"path\"]" in br)
chk("bridge: quitApp quits the whole app", "def quitApp" in br and "QCoreApplication.quit()" in br)
chk("bridge: a remembered signed manifest blocks offline too", "_mandatory_from_memory" in br and "verify_manifest(doc)" in br)
chk("overlays stay off while blocked", ov.count('getattr(self.bridge, "blocked", False)') >= 2)
chk("window: covers everything, no Esc, update / close buttons", "Keys.onPressed" in qml and "backend.installUpdate()" in qml and "backend.quitApp()" in qml
    and "acceptedButtons: Qt.AllButtons" in qml)
chk("window: closing it quits during a mandatory update", "backend.update.mandatory === true) backend.quitApp()" in mainq)
chk("app: the window comes up for a mandatory update", "mandatoryShown.connect" in app)
chk("app: QTimer is imported once at the top (no local shadowing)", app.count("from PySide6.QtCore import QTimer") == 1)
S = E.Settings.DEFAULTS if hasattr(E.Settings, "DEFAULTS") else {}
chk("settings: mandatory keys", "mandatory_manifest" in engine_source() and "mandatory_tries" in engine_source())
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
for k in ("Hold on, time traveller!", "Update now", "Close Lmonitor", "Required update", "Try again"):
    chk("fa: " + k, json.dumps(k) + ":" in fa)
chk("docs: how to publish a mandatory release", exists("docs", "RELEASING.md") and "--mandatory" in read("docs", "RELEASING.md"))
chk("every installer build signs its update file too", "sign_release.py" in read("scripts", "build_installer.bat") and "--mandatory" in read("scripts", "build_installer.bat"))
chk("tools: sign_release never ships the secret key", "release_ed25519.key" in read("tools", "sign_release.py") and not exists("release_ed25519.key"))

# ---- 8. logo assets
for p in (("assets", "Lmonitor.ico"), ("lmonitor", "qt", "qml", "Lmonitor", "logo.png"), ("lmonitor", "qt", "qml", "Lmonitor", "logo_small.png"),
          ("docs", "brand", "lmonitor-logo.svg"), ("docs", "brand", "lmonitor-mark-small.svg"), ("docs", "brand", "lmonitor-logo-256.png")):
    chk("logo: " + "/".join(p), exists(*p))
ico = open(_os.path.join(ROOT, "assets", "Lmonitor.ico"), "rb").read()
n = int.from_bytes(ico[4:6], "little")
sizes = sorted({(ico[6 + 16 * k] or 256) for k in range(n)})
chk("logo: icon has 16..256 px", 16 in sizes and 32 in sizes and 48 in sizes and 256 in sizes)
iss = read("installer.iss") if exists("installer.iss") else ""
chk("installer: uses Lmonitor.ico", "Lmonitor.ico" in iss or "Lmonitor.ico" in read("scripts", "build_app.bat"))

# ---- 9. desktop fan channels
def S(kind, name, v, typ="Fan"): return (kind, kind + " chip", typ, name, v)
memo = {}
ch = hw_ident.fan_channels([S("Nuvoton", "CPU Fan", 900), S("Nuvoton", "Fan #2", 0), S("Nuvoton", "Fan #3", None),
                            S("GpuNvidia", "GPU Fan", 1500), S("Psu", "PSU Fan", 700)], memo)
names = [c["name"] for c in ch]
chk("fans: GPU and PSU fans are not case fans", "GPU Fan" not in names and "PSU Fan" not in names)
chk("fans: spinning / idle / unreadable", {c["name"]: c["state"] for c in ch}.get("CPU Fan") == "spinning"
    and {c["name"]: c["state"] for c in ch}.get("Fan #3") == "unreadable")
chk("fans: a channel that never turned is not confirmed", not [c for c in ch if c["name"] == "Fan #2"][0]["confirmed"])
chk("fans: no sensors -> no channels", hw_ident.fan_channels([], {}) == [])
memo = {}
for k in range(6):
    ch = hw_ident.fan_channels([S("Nuvoton", "Fan #1", 1200 + k * 7), S("EC", "Fan 1", 1201 + k * 7)], memo)
chk("fans: the same fan through two chips counts once", len([c for c in ch if not c.get("dup_of")]) == 1)
for n_f in (1, 3, 6):
    ch = hw_ident.fan_channels([S("Nuvoton", "Fan #%d" % k, 800 + 200 * k) for k in range(n_f)], {})
    chk("fans: %d channels -> %d confirmed (no fixed count)" % (n_f, n_f), len([c for c in ch if c["confirmed"]]) == n_f)
ds = read("lmonitor", "qt", "qml", "yourpc", "DesktopScene.qml")
chk("desktop map: fan hit boxes follow the drawn fan (72 px), no big box over the board", "72, 72" in ds or "72,72" in ds)

# ---- 10. network usage: a "dirty" copy of Windows' records is recovered, not shown as "no data"
nu = E.NetUsage()
calls = []
nu._copy = lambda folder: calls.append("copy") or _os.path.join(folder, "SRUDB.dat")
def rc(path, folder):
    calls.append("read")
    if calls.count("read") == 1: raise OSError("attach failed (-550)")
    return [], []
nu._read_copy = rc
nu._recover = lambda folder: calls.append("recover") or True
nu._load()
chk("net usage: dirty copy -> logs replayed -> read", calls == ["copy", "read", "recover", "read"] and nu.loaded and not nu.error)
nu2 = E.NetUsage(); nu2._copy = lambda f: _os.path.join(f, "x"); nu2._recover = lambda f: False
def always_dirty(p_, f): raise OSError("attach failed (-550)")
nu2._read_copy = always_dirty
_sleep = time.sleep; time.sleep = lambda s_: None
try:
    nu2._load(); chk("net usage: still dirty -> a clear message", False)
except OSError as e:
    chk("net usage: still dirty -> a clear message", "Windows was busy" in str(e))
finally:
    time.sleep = _sleep
chk("net usage: the engine is let go after a failed attach", "JetTerm(self.inst)                      # let go" in engine_source())
chk("net usage: Lmonitor's own count is shown when Windows' records cannot be read", "partial=" in read("lmonitor", "backend.py")
    and "page.d.partial" in read("lmonitor", "qt", "qml", "pages", "NetUsagePage.qml"))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
