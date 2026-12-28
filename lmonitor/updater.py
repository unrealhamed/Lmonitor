"""Update check against GitHub Releases (no UI imports).

latest()  -> info dict when a newer release with an installer exists, else None
download() saves the installer after checking host, size and (if given) SHA-256
write_install_script() makes the script that installs it silently and restarts Lmonitor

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
import ssl
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlparse

REPO = "unrealhamed/Lmonitor"
# the list, not /releases/latest: a release marked as pre-release counts too, and GitHub leaves those out there
API = "https://api.github.com/repos/%s/releases?per_page=20" % REPO
PAGE = "https://github.com/%s/releases" % REPO
MANIFEST = "lmonitor-update.json"
# the release key's public half (tools/sign_release.py --new-key); the secret half never ships
PUBLIC_KEY = "fec67974128841883ae59dbc34b0ea61d49c0b458eb60ad9c56e4972a1d7e768"


class UpdateError(Exception):
    pass


class BadFile(UpdateError):
    """The file arrived, but not whole or not the signed one."""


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


def _context():
    """Windows' trusted certificates plus Mozilla's list (certifi, 1.40.1). Windows fetches a root
    certificate it does not have yet only for its own programs, so on an older Windows that had never
    met the root GitHub uses, every check failed with CERTIFICATE_VERIFY_FAILED (the browser worked).
    The installer itself is still checked by its signed size and SHA-256."""
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


def _urlopen(req, timeout=15):
    return urllib.request.urlopen(req, timeout=timeout, context=_context())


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


def manifest_info(m, tag=None):
    """The download info of a verified manifest (also usable offline, from the remembered one).
    tag: the release's real tag (1.29.0 fix: a release tagged "1.29.0" instead of "v1.29.0" gave
    a download link that did not exist)."""
    tag = tag or "v" + m["version"]
    return {"version": m["version"], "name": m["installer"], "size": m["size"], "sha256": m["sha256"],
            "url": "https://github.com/%s/releases/download/%s/%s" % (REPO, tag, m["installer"]),
            "page": "https://github.com/%s/releases/tag/%s" % (REPO, tag), "notes": "",
            "reason_en": m.get("reason_en", ""), "reason_fa": m.get("reason_fa", "")}


def fetch_manifest(tag, opener=_urlopen, sure=False):
    """The release's manifest document ({"payload", "signature"}) or None (none attached / not readable).
    sure: a lost connection is raised, it does not mean that there is none."""
    try:
        with _get("https://github.com/%s/releases/download/%s/%s" % (REPO, tag, MANIFEST), opener) as r:
            data = r.read(65536)
        return json.loads(data.decode("utf-8"))
    except Exception as e:
        if sure and isinstance(e, OSError) and getattr(e, "code", None) != 404:
            raise
        return None


def _newest(rels):
    """The highest version of the public releases (pre-releases too), or {}."""
    rels = [r for r in rels if not r.get("draft") and parse_version(r.get("tag_name", ""))]
    return max(rels, key=lambda r: parse_version(r["tag_name"]), default={})


def latest(current, opener=_urlopen):
    listed = True
    try:
        with _get(API, opener) as r:
            rel = _newest(json.loads(r.read(8 << 20).decode("utf-8")))
    except urllib.error.HTTPError as e:
        if e.code not in (403, 429):                 # API limit (60/hour per IP): the page's own feed
            raise
        with _get(PAGE + ".atom", opener) as r:
            tags = re.findall(r"/releases/tag/([^\"'<>\s]+)", r.read(8 << 20).decode("utf-8", "replace"))
        rel, listed = _newest([{"tag_name": t, "html_url": PAGE + "/tag/" + t} for t in tags]), False
    new, old = parse_version(rel.get("tag_name", "")), parse_version(current)
    if not new or not old or new <= old:
        return None
    # the signed manifest, when the release has one: exact size / SHA-256, mandatory or not
    tag = rel.get("tag_name", "")
    doc = fetch_manifest(tag, opener, sure=not listed)      # "no update" would lift a required one that was seen before
    m = verify_manifest(doc) if doc else None
    if m and parse_version(m["version"]) == new:
        doc = dict(doc, tag=tag)                     # remembered with it: the download link offline too
        info = manifest_info(m, tag)
        info.update(page=rel.get("html_url", "") or info["page"], notes=clean_notes(rel.get("body") or ""),
                    mandatory=is_mandatory(m, current), manifest=doc, signed=True)
        return info
    if not listed:                                   # the feed also names bare tags: only a signed manifest proves a release
        return None
    # no signed manifest: an optional update, and only with the installer OF THIS VERSION. (1.29.0
    # fix: a release tagged 1.29.0 that carried Lmonitor_Setup_1.28.2.exe was offered to 1.28.2,
    # which installed 1.28.2 again and was offered the same update again - an endless loop.)
    want = "Lmonitor_Setup_%s.exe" % ".".join(map(str, new))
    for a in rel.get("assets", []):
        url = a.get("browser_download_url", "")
        if a.get("name", "") == want and urlparse(url).hostname == "github.com":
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


def download(info, folder, opener=_urlopen, progress=None):
    """Downloads the installer to folder; progress(done, total) while it comes in. A mandatory
    update needs its signed size and SHA-256 (else UpdateError). An interrupted or wrong download
    leaves nothing behind (the .part file is removed)."""
    if info.get("mandatory") and not (info.get("signed") and info.get("sha256") and info.get("size")):
        raise UpdateError("The information of this update is not complete.")
    # 1.40.0: never an installer that cannot be checked (it will run with administrator rights)
    if not re.fullmatch(r"[0-9a-f]{64}", str(info.get("sha256") or "").lower()):
        raise UpdateError("We could not make sure this version is safe. Download it from the release page.")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, info["name"])
    part, h = path + ".part", hashlib.sha256()
    try:
        try:
            r = _get(info["url"], opener, 60)
        except urllib.error.HTTPError as e:
            if e.code not in (404, 410):
                raise                       # GitHub is busy or down: not a missing file
            raise UpdateError("The new version was not found on the download page (error %s)." % e.code)
        done, total = 0, info.get("size")
        with r, open(part, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 16), b""):
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if total and done > total:
                    raise BadFile("The downloaded file was not complete. Try again.")
                if progress:
                    progress(done, total)
        if info["size"] is not None and done < info["size"]:
            raise ConnectionError("the download ended after %d of %d bytes" % (done, info["size"]))      # a line closed quietly gives no error of its own
        if info["sha256"] and h.hexdigest() != info["sha256"].lower():
            raise BadFile("The downloaded file was not the right one, so it was not installed.")
        os.replace(part, path)
        return path
    finally:
        if os.path.exists(part):
            os.remove(part)


def updates_folder(exe_dir=None):
    """Where the installer is downloaded to. Next to the installed program: under Program Files only
    administrators can write there, so nobody can swap the checked installer before it runs (it was in
    the user's own AppData, where any program can). Not writable: the old place."""
    old = old_updates_folder()
    if not exe_dir:
        return old
    folder = os.path.join(exe_dir, "updates")
    try:
        os.makedirs(folder, exist_ok=True)
        probe = os.path.join(folder, ".write")
        with open(probe, "w"):
            pass
        os.remove(probe)
        return folder
    except OSError:
        return old


def old_updates_folder():
    return os.path.join(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(), "Lmonitor", "updates")


START_FLAGS = 0x08000000 | 0x00000200   # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP (not DETACHED)
RESULT = "install_result.txt"         # next to the downloaded installer: "<exit code> <version>"
WAIT_EXIT_S = 60                      # how long the script waits for Lmonitor to close


def write_install_script(setup, exe, pid, version, folder):
    """The installer run, as a small .cmd next to the download (1.29.0). It
    1. waits until THIS Lmonitor (pid) has really exited - up to WAIT_EXIT_S s. Before, a fixed 2 s
       wait was used; Lmonitor needs longer to close (sensor driver, threads), and the installer,
       which refuses to run while Lmonitor's mutex exists, then quietly gave up in silent mode,
    2. runs the installer silently with a log,
    The app starts it with CREATE_NO_WINDOW only (START_FLAGS): as a DETACHED process, cmd has
    no console and tasklist answers nothing, so the wait ended at once.
    3. writes its exit code and the version to RESULT (the next start reads it: installed, or
       "the update could not be installed" - never a silent loop),
    4. starts Lmonitor again (the new one, or the untouched old one when setup failed).
    -> the script's path."""
    os.makedirs(folder, exist_ok=True)
    script = os.path.join(folder, "install_update.cmd")
    log = os.path.join(folder, "install_log.txt")
    result = os.path.join(folder, RESULT)
    image = os.path.basename(exe)
    q = lambda p: p.replace("%", "%%")            # a "%" in a folder name is only a "%"
    setup, log, result, seen, exe, image = map(q, (setup, log, result, os.path.join(folder, "running.txt"), exe, image))
    # UTF-8: a Windows user name or folder in Persian, Russian ... was written as "????" and the update
    # could not find its own files (1.40.0)
    lines = ["@echo off", r"%SystemRoot%\System32\chcp.com 65001 >nul", "setlocal DisableDelayedExpansion", "set /a n=0", ":wait",
             # is that Lmonitor still running? Into a file, not through a pipe: a pipe ends the whole
             # script when cmd runs without a console (the wait was skipped and nothing installed)
             r'%%SystemRoot%%\System32\tasklist.exe /FI "PID eq %d" /NH > "%s" 2>nul' % (int(pid), seen),
             r'%%SystemRoot%%\System32\findstr.exe /I /C:"%s" "%s" >nul' % (image, seen),
             "if errorlevel 1 goto run",
             "set /a n+=1",
             "if %%n%% geq %d goto run" % WAIT_EXIT_S,
             r'%SystemRoot%\System32\ping.exe -n 2 127.0.0.1 >nul',
             "goto wait",
             ":run",
             # 1.45.0: the part that is always on closes a moment later than the window; setup does not run beside it
             "set /a n=0", ":core",
             r'%%SystemRoot%%\System32\tasklist.exe /FI "IMAGENAME eq LmonitorCore.exe" /NH > "%s" 2>nul' % seen,
             r'%%SystemRoot%%\System32\findstr.exe /I /C:"LmonitorCore.exe" "%s" >nul' % seen,
             "if errorlevel 1 goto setup",
             "set /a n+=1",
             r"if %n% geq 12 %SystemRoot%\System32\taskkill.exe /F /IM LmonitorCore.exe >nul 2>&1",
             "if %n% geq 15 goto setup",
             r'%SystemRoot%\System32\ping.exe -n 2 127.0.0.1 >nul',
             "goto core",
             ":setup",
             'del "%s" >nul 2>&1' % seen,
             r'%SystemRoot%\System32\ping.exe -n 2 127.0.0.1 >nul',
             '"%s" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /LOG="%s"' % (setup, log),
             '> "%s" echo %%errorlevel%% %s' % (result, version),
             'start "" "%s"' % exe]
    with open(script, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    return script


def read_install_result(folder):
    """(exit code, version) of the last update install, or None; the file is removed (read once)."""
    path = os.path.join(folder, RESULT)
    try:
        with open(path, encoding="ascii", errors="replace") as f:
            parts = f.read().split()
        os.remove(path)
        return int(parts[0]), parts[1] if len(parts) > 1 else ""
    except (OSError, ValueError, IndexError):
        return None
