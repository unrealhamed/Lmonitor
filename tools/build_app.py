"""Builds the app for Android (android/) with the version of the desktop app.   python tools/build_app.py [release|proof] [--version X.Y.Z] [--out file.apk]
release: signed with the key in %USERPROFILE%\\.lmonitor (never in the repository); proof: the same app for the tests (tools/verify/android.py).
Needs a JDK 17, Gradle and the Android SDK; LMONITOR_ANDROID names their folder (jdk, gradle, sdk, home inside it)."""
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.environ.get("LMONITOR_ANDROID", r"D:\App\Android")

KEY = os.path.expanduser(r"~\.lmonitor\lmonitor-android.properties")


def env():
    e = dict(os.environ, JAVA_HOME=os.path.join(HOME, "jdk"), ANDROID_HOME=os.path.join(HOME, "sdk"), ANDROID_SDK_ROOT=os.path.join(HOME, "sdk"),
             ANDROID_USER_HOME=os.path.join(HOME, "home"), ANDROID_AVD_HOME=os.path.join(HOME, "home", "avd"), GRADLE_USER_HOME=os.path.join(HOME, "home", "gradle"))
    return e


def version():
    with open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8") as f:
        return re.search(r'VERSION\s*=\s*"([\d.]+)"', f.read()).group(1)


def build(kind="release", ver=None, out=None):
    """The path of the finished file."""
    if not os.path.isdir(os.path.join(HOME, "jdk")):
        raise SystemExit(f"No Android tools in {HOME} (LMONITOR_ANDROID)")
    if kind == "release" and not os.path.exists(KEY):
        raise SystemExit("The key of the app is missing: %USERPROFILE%\\.lmonitor\\lmonitor-android.properties")
    cmd = [os.path.join(HOME, "gradle", "bin", "gradle.bat"), "-p", os.path.join(ROOT, "android"), f"assemble{kind.title()}", "--no-daemon", "--console=plain", "-q"] + ([f"-Plm.version={ver}"] if ver else [])
    for last in (False, True):                  # a virus scanner may hold a file it has just seen: once more
        r = subprocess.run(cmd, env=env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        if not r.returncode:
            break
        if last or "being used by another process" not in r.stdout:
            print(r.stdout[-4000:])
            raise SystemExit("The app was not built")
        time.sleep(3)
    made = os.path.join(ROOT, "android", "app", "build", "outputs", "apk", kind, f"app-{kind}.apk")
    out = out or os.path.join(ROOT, "_output", "Lmonitor.apk" if kind == "release" else "Lmonitor-proof.apk")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(made, out)
    print(f"{out}: {ver or version()}, {os.path.getsize(out):,} bytes")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    get = lambda k: a[a.index(k) + 1] if k in a else None
    if "--if-ready" in a and not (os.path.isdir(os.path.join(HOME, "jdk")) and os.path.exists(KEY)):
        print("NOTE: no Android tools or no key for the app: this build has no app for the phone in it (docs/BUILD.md)")
        sys.exit(0)
    build("proof" if "proof" in a else "release", get("--version"), get("--out"))
