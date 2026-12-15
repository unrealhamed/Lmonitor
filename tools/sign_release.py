"""Signs a release for Lmonitor's updater: writes lmonitor-update.json next to the installer.

usage:
  python tools/sign_release.py --new-key                       (once: makes the release key)
  python tools/sign_release.py <installer.exe> [--mandatory] [--min-version X.Y.Z]
                               [--reason-en "..."] [--reason-fa "..."]

The manifest says which installer belongs to the release (name, size, SHA-256), whether the update
is mandatory and from which version on; it is signed with the release key (Ed25519). The app only
holds the public key (lmonitor/updater.py PUBLIC_KEY): it makes an update mandatory, and runs a
downloaded installer, only when the signature is valid and the installer's size and SHA-256 match.

The secret key lives OUTSIDE the project (never commit it, back it up somewhere safe):
  %USERPROFILE%\\.lmonitor\\release_ed25519.key        (or the path in LMONITOR_RELEASE_KEY)
Lose it and no further update can be made mandatory for the versions that trust its public key.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from lmonitor import ed25519  # noqa: E402

KEY = os.environ.get("LMONITOR_RELEASE_KEY") or os.path.join(os.path.expanduser("~"), ".lmonitor", "release_ed25519.key")


def new_key():
    if os.path.exists(KEY):
        sys.exit("A key already exists: %s (not overwritten)" % KEY)
    os.makedirs(os.path.dirname(KEY), exist_ok=True)
    sk = os.urandom(32)
    with open(KEY, "w") as f:
        f.write(sk.hex())
    print("secret key:", KEY)
    print("public key (put it in lmonitor/updater.py PUBLIC_KEY):", ed25519.public_key(sk).hex())


def manifest(installer, mandatory=False, min_version="", reason_en="", reason_fa="", sk=None):
    name = os.path.basename(installer)
    m = re.fullmatch(r"Lmonitor_Setup_(\d+(?:\.\d+)+)\.exe", name)
    if not m:
        raise SystemExit("The installer must be named Lmonitor_Setup_X.Y.Z.exe")
    h = hashlib.sha256()
    with open(installer, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    payload = {"product": "Lmonitor", "version": m.group(1), "installer": name, "size": os.path.getsize(installer),
               "sha256": h.hexdigest(), "mandatory": bool(mandatory), "min_version": min_version or "",
               "reason_en": reason_en, "reason_fa": reason_fa}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    if sk is None:
        with open(KEY) as f:
            sk = bytes.fromhex(f.read().strip())
    return {"payload": base64.b64encode(raw).decode("ascii"),
            "signature": base64.b64encode(ed25519.sign(sk, raw)).decode("ascii"),
            "key": ed25519.public_key(sk).hex()[:16]}


def old_reasons(path, installer):
    """(English, Persian) reason of the manifest that is there now, if it is for the same version."""
    try:
        with open(path, encoding="utf-8") as f:
            m = json.loads(base64.b64decode(json.load(f)["payload"]).decode("utf-8"))
        if m.get("installer") == os.path.basename(installer):
            return str(m.get("reason_en") or ""), str(m.get("reason_fa") or "")
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return "", ""


def main():
    a = argparse.ArgumentParser()
    a.add_argument("installer", nargs="?")
    a.add_argument("--new-key", action="store_true")
    a.add_argument("--mandatory", action="store_true")
    a.add_argument("--min-version", default="")
    a.add_argument("--reason-en", default="")
    a.add_argument("--reason-fa", default="")
    o = a.parse_args()
    if o.new_key:
        return new_key()
    if not o.installer:
        a.error("give the installer, or --new-key")
    out = os.path.join(os.path.dirname(os.path.abspath(o.installer)), "lmonitor-update.json")
    if not (o.reason_en or o.reason_fa):            # built again: the reasons of this version stay
        o.reason_en, o.reason_fa = old_reasons(out, o.installer)
    doc = manifest(o.installer, o.mandatory, o.min_version, o.reason_en, o.reason_fa)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    print("written:", out, "(attach it to the GitHub release next to the installer)")


if __name__ == "__main__":
    main()
