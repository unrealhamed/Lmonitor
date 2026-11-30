"""Update check against GitHub Releases (no UI imports).

latest()  -> info dict when a newer release with an installer exists, else None
download() saves the installer after checking host, size and (if given) SHA-256
install_command() is the command line that installs it silently and restarts Lmonitor

Mandatory updates (1.28.1): a release may carry lmonitor-update.json, a manifest signed with the
release key (tools/sign_release.py, Ed25519). Only a manifest whose signature checks out with
PUBLIC_KEY counts: it gives the installer's exact size and SHA-256, and says whether the update is
mandatory (or from which version on). A missing / unsigned / tampered manifest never makes an update
mandatory, and a mandatory update's installer is only run when it matches the signed SHA-256.
"""
import base64
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import urlparse

REPO = "unrealhamed/Lmonitor"
API = "https://api.github.com/repos/%s/releases/latest" % REPO
MANIFEST = "lmonitor-update.json"
# the release key's public half (tools/sign_release.py --new-key); the secret half never ships
PUBLIC_KEY = "fec67974128841883ae59dbc34b0ea61d49c0b458eb60ad9c56e4972a1d7e768"


class UpdateError(Exception):
    pass


def parse_version(text):
    """'v1.15.3' / '1.15.3-dev' -> (1, 15, 3); anything else -> None."""
    m = re.match(r"v?(\d+(?:\.\d+)*)", str(text).strip())
    return tuple(int(n) for n in m.group(1).split(".")) if m else None


def clean_notes(body, max_lines=14):
    """The release's own text, short and plain: no Markdown marks, no images, no links."""
    out = []
    for ln in str(body).replace("\r", "").split("\n"):
        ln = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", ln)            # images
        ln = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", ln)       # links -> their text
        ln = re.sub(r"[*_`]+", "", ln).strip()
        ln = re.sub(r"^#+\s*", "", ln)
        if ln.startswith(("- ", "+ ")):
            ln = "•  " + ln[2:]
        if ln:
            out.append(ln[:160])
        if len(out) >= max_lines:
            break
    return "\n".join(out)


def _get(url, opener, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Lmonitor"})
    return opener(req, timeout=timeout)


def verify_manifest(doc, key=None):
    """The signed payload of a manifest ({"payload", "signature"}) as a dict, or None when it is not
    signed by the release key or is not a valid Lmonitor manifest."""
    from lmonitor import ed25519
    try:
        raw = base64.b64decode(doc["payload"], validate=True)
        sig = base64.b64decode(doc["signature"], validate=True)
        if not ed25519.verify(bytes.fromhex(key or PUBLIC_KEY), raw, sig):
            return None
        m = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    ok = (isinstance(m, dict) and m.get("product") == "Lmonitor" and parse_version(m.get("version"))
          and re.fullmatch(r"Lmonitor_Setup_[\d.]+\.exe", str(m.get("installer", "")))
          and isinstance(m.get("size"), int) and m["size"] > 0
          and re.fullmatch(r"[0-9a-f]{64}", str(m.get("sha256", ""))))
    return m if ok else None


def is_mandatory(m, current):
    """A verified manifest makes the update mandatory for `current` when it is newer and says so,
    or when `current` is below its min_version."""
    new, cur = parse_version(m.get("version")), parse_version(current)
    if not new or not cur or new <= cur:
        return False
    if m.get("mandatory") is True:
        return True
    floor = parse_version(m.get("min_version") or "")
    return bool(floor and cur < floor)


def manifest_info(m):
    """The download info of a verified manifest (also usable offline, from the remembered one)."""
    tag = "v" + m["version"]
    return {"version": m["version"], "name": m["installer"], "size": m["size"], "sha256": m["sha256"],
            "url": "https://github.com/%s/releases/download/%s/%s" % (REPO, tag, m["installer"]),
            "page": "https://github.com/%s/releases/tag/%s" % (REPO, tag), "notes": "",
            "reason_en": m.get("reason_en", ""), "reason_fa": m.get("reason_fa", "")}


def fetch_manifest(tag, opener=urllib.request.urlopen):
    """The release's manifest document ({"payload", "signature"}) or None (none attached / not readable)."""
    try:
        with _get("https://github.com/%s/releases/download/%s/%s" % (REPO, tag, MANIFEST), opener) as r:
            data = r.read(65536)
        return json.loads(data.decode("utf-8"))
    except Exception:
        return None


def latest(current, opener=urllib.request.urlopen):
    try:
        with _get(API, opener) as r:
            rel = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code not in (403, 429):                 # API limit (60/hour per IP): use the web redirect
            raise
        with _get("https://github.com/%s/releases/latest" % REPO, opener) as r:
            url = r.geturl()
        tag = url.rsplit("/", 1)[-1]
        name = "Lmonitor_Setup_%s.exe" % ".".join(map(str, parse_version(tag) or ()))
        rel = {"tag_name": tag, "html_url": url, "assets": [{"name": name, "size": None,
               "browser_download_url": "https://github.com/%s/releases/download/%s/%s" % (REPO, tag, name)}]}
    new, old = parse_version(rel.get("tag_name", "")), parse_version(current)
    if rel.get("draft") or rel.get("prerelease") or not new or not old or new <= old:
        return None
    # the signed manifest, when the release has one: exact size / SHA-256, mandatory or not
    doc = fetch_manifest(rel.get("tag_name", ""), opener)
    m = verify_manifest(doc) if doc else None
    if m and parse_version(m["version"]) == new:
        info = manifest_info(m)
        info.update(page=rel.get("html_url", "") or info["page"], notes=clean_notes(rel.get("body") or ""),
                    mandatory=is_mandatory(m, current), manifest=doc, signed=True)
        return info
    for a in rel.get("assets", []):
        url = a.get("browser_download_url", "")
        if re.fullmatch(r"Lmonitor_Setup_.+\.exe", a.get("name", "")) and urlparse(url).hostname == "github.com":
            digest = a.get("digest") or ""
            return {"version": ".".join(map(str, new)), "url": url, "name": a["name"],
                    "size": a.get("size"), "page": rel.get("html_url", ""),
                    "notes": clean_notes(rel.get("body") or ""),
                    "sha256": digest[7:] if digest.startswith("sha256:") else None,
                    "mandatory": False, "signed": False}
    return None


def file_matches(path, size, sha256):
    """The file on disk is exactly the one the manifest names (checked again right before it runs)."""
    try:
        if size is not None and os.path.getsize(path) != size:
            return False
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest() == str(sha256).lower()
    except OSError:
        return False


def download(info, folder, opener=urllib.request.urlopen, progress=None):
    """Downloads the installer to folder; progress(done, total) while it comes in. A mandatory
    update needs its signed size and SHA-256 (else UpdateError). An interrupted or wrong download
    leaves nothing behind (the .part file is removed)."""
    if info.get("mandatory") and not (info.get("signed") and info.get("sha256") and info.get("size")):
        raise UpdateError("A mandatory update needs a signed manifest")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, info["name"])
    part, h = path + ".part", hashlib.sha256()
    try:
        try:
            r = _get(info["url"], opener, 60)
        except urllib.error.HTTPError as e:
            raise UpdateError("%s was not found on the release (HTTP %s)" % (info["name"], e.code))
        done, total = 0, info.get("size")
        with r, open(part, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 16), b""):
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if total and done > total:
                    raise UpdateError("Downloaded file is larger than expected")
                if progress:
                    progress(done, total)
        if info["size"] is not None and os.path.getsize(part) != info["size"]:
            raise UpdateError("Downloaded file has the wrong size")
        if info["sha256"] and h.hexdigest() != info["sha256"].lower():
            raise UpdateError("Downloaded file does not match its SHA-256")
        os.replace(part, path)
        return path
    finally:
        if os.path.exists(part):
            os.remove(part)


def install_command(setup, exe):
    """One cmd line: wait for Lmonitor to exit, install silently, start it again."""
    return 'ping -n 3 127.0.0.1 >nul & "%s" /SILENT /SUPPRESSMSGBOXES /NORESTART & start "" "%s"' % (setup, exe)
