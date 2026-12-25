import os as _os, sys, io, json, hashlib, tempfile
sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from lmonitor import updater as U

ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

SETUP = b"fake installer bytes"
def release(tag="v1.15.3", url=None, size=None, digest=None, pre=False, name="Lmonitor_Setup_1.15.3.exe"):
    a = {"name": name, "size": len(SETUP) if size is None else size,
         "browser_download_url": url or "https://github.com/unrealhamed/Lmonitor/releases/download/%s/%s" % (tag, name)}
    if digest: a["digest"] = digest
    return {"tag_name": tag, "html_url": "https://github.com/unrealhamed/Lmonitor/releases/tag/" + tag,
            "prerelease": pre, "draft": False, "assets": [a]}
def opener(payload):
    return lambda req, timeout=None: io.BytesIO(payload if isinstance(payload, bytes) else json.dumps([payload] if "tag_name" in payload else payload).encode())

chk("parse v-prefixed", U.parse_version("v1.15.3") == (1, 15, 3))
chk("parse -dev suffix", U.parse_version("1.15.3-dev") == (1, 15, 3))
chk("parse junk is None", U.parse_version("latest") is None)
chk("compares numbers, not text", U.parse_version("1.10.0") > U.parse_version("1.9.0"))

info = U.latest("1.15.2", opener(release()))
chk("newer release is reported", info and info["version"] == "1.15.3" and info["url"].endswith("Lmonitor_Setup_1.15.3.exe"))
chk("same version -> nothing", U.latest("1.15.3", opener(release())) is None)
chk("older release -> nothing", U.latest("1.16.0", opener(release())) is None)
chk("a pre-release counts too (beta)", (U.latest("1.15.2", opener(release(pre=True))) or {}).get("version") == "1.15.3")
chk("the newest of the list is offered, drafts are not", U.latest("1.15.2", opener([release(), dict(release("v1.15.9", name="Lmonitor_Setup_1.15.9.exe"), draft=True),
    release("v1.15.4", name="Lmonitor_Setup_1.15.4.exe", pre=True)]))["version"] == "1.15.4")
chk("no installer asset -> nothing", U.latest("1.15.2", opener(release(name="notes.txt"))) is None)
chk("foreign download host is refused", U.latest("1.15.2", opener(release(url="https://evil.example/Lmonitor_Setup_1.15.3.exe"))) is None)

good = "sha256:" + hashlib.sha256(SETUP).hexdigest()
d = tempfile.mkdtemp()
p = U.download(U.latest("1.15.2", opener(release(digest=good))), d, opener(SETUP))
chk("download saves the file", open(p, "rb").read() == SETUP)
def raises(f):
    try: f()
    except U.UpdateError: return True
    return False
chk("no digest and no signed manifest: not downloaded (1.40.0: it would run unchecked)", raises(lambda: U.download(U.latest("1.15.2", opener(release())), d, opener(SETUP))))
chk("wrong SHA-256 is rejected", raises(lambda: U.download(U.latest("1.15.2", opener(release(digest="sha256:" + "0" * 64))), d, opener(SETUP))))
chk("wrong size is rejected", raises(lambda: U.download(U.latest("1.15.2", opener(release(size=5, digest=good))), d, opener(SETUP))))
chk("bad download leaves no .part file behind", not [f for f in _os.listdir(d) if f.endswith(".part")])

# GitHub API says "403 rate limit exceeded" (60 requests/hour per IP): the releases page's own feed instead
import base64, urllib.error
from lmonitor import ed25519
SEED = b"\x07" * 32
def limited(tag, signed=True):
    raw = json.dumps({"product": "Lmonitor", "version": tag.lstrip("v"), "installer": "Lmonitor_Setup_%s.exe" % tag.lstrip("v"), "size": 5, "sha256": "0" * 64}).encode()
    man = {"payload": base64.b64encode(raw).decode(), "signature": base64.b64encode(ed25519.sign(SEED, raw)).decode()}
    def op(req, timeout=None):
        if "api.github.com" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 403, "rate limit exceeded", {}, None)
        if req.full_url.endswith(U.MANIFEST):
            return io.BytesIO(json.dumps(man).encode() if signed else b"no")
        return io.BytesIO(('<link href="https://github.com/unrealhamed/Lmonitor/releases/tag/v1.0.0"/><link href="https://github.com/unrealhamed/Lmonitor/releases/tag/%s"/>' % tag).encode())
    return op
real_key, U.PUBLIC_KEY = U.PUBLIC_KEY, ed25519.public_key(SEED).hex()
fb = U.latest("1.15.2", limited("v1.15.3"))
chk("rate limited: newer release still found", fb and fb["version"] == "1.15.3" and fb["signed"])
chk("rate limited: installer URL is the release asset", fb and fb["url"] == "https://github.com/unrealhamed/Lmonitor/releases/download/v1.15.3/Lmonitor_Setup_1.15.3.exe")
chk("rate limited: same version -> nothing", U.latest("1.15.3", limited("v1.15.3")) is None)
chk("rate limited: a bare tag without a signed manifest is no release", U.latest("1.15.2", limited("v1.15.3", False)) is None)
U.PUBLIC_KEY = real_key
def other_error(req, timeout=None): raise urllib.error.HTTPError(req.full_url, 500, "server error", {}, None)
try: U.latest("1.15.2", other_error); err500 = False
except urllib.error.HTTPError: err500 = True
chk("other HTTP errors are still reported", err500)

# the release has no file with the expected name -> a clear message, not a bare "HTTP Error 404"
def missing(req, timeout=None): raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
try: U.download(dict(fb, sha256="0" * 64), tempfile.mkdtemp(), missing); msg = ""
except U.UpdateError as e: msg = str(e)
chk("missing installer: a clear message", "was not found" in msg and "404" in msg)
print("phase21: %d ok, %d failed" % (ok, bad))
