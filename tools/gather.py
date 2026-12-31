"""All files of one version in one folder: <the main checkout>/_output/Lmonitor X.Y.Z/ (the installer, the forced-update file, the app for Android, the text of the release).
Called at the end of scripts/build_installer.bat. It only copies: the updater, the tests and the build keep their own paths."""
import hashlib
import os
import shutil
import subprocess
import sys

from build_app import ROOT, version


def main():
    ver = version()
    git = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    top = os.path.dirname(git) if git.endswith(".git") else ROOT          # (a worktree lies deep inside a hidden folder: nobody looks there)
    to = os.path.join(top, "_output", "Lmonitor " + ver)
    os.makedirs(to, exist_ok=True)
    here = lambda *p: os.path.join(ROOT, *p)
    want = [here("_output", f"Lmonitor_Setup_{ver}.exe"), here("_output", "lmonitor-update.json"), here("_build_qt", "dist", "Lmonitor", "Lmonitor.apk"), here("_output", f"release-{ver}.md")]
    for f in want:
        there = os.path.join(to, os.path.basename(f))
        if os.path.exists(f):
            shutil.copy2(f, there)
        elif os.path.exists(there):
            os.remove(there)                                             # never one file of an older build beside new ones
        print(("  " if os.path.exists(f) else "  MISSING ") + os.path.basename(f))
    text, setup = os.path.join(to, f"release-{ver}.md"), os.path.join(to, f"Lmonitor_Setup_{ver}.exe")
    if os.path.exists(text) and os.path.exists(setup):                   # the text names the sum of exactly this installer
        with open(setup, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        with open(text, encoding="utf-8", newline="") as f:
            s = f.read()
        with open(text, "w", encoding="utf-8", newline="") as f:
            f.write(s.replace("@@SHA@@", sha))
    print("All files of this version: " + to)
    return 0 if all(os.path.exists(f) for f in want[:2]) else 1


if __name__ == "__main__":
    sys.exit(main())
