"""Builds LmonitorCore.exe (native/core, C++ with Zig's compiler) and LmonitorSensors.exe (native/helper, C# with Windows' own compiler).

    python tools/build_core.py [folder]       -> both beside Lmonitor.exe in that folder

LMONITOR_LAGLOG=1: a build that writes core.log beside the settings while a game is recorded (native/core/f9_report.py reads it). Never for a release.

Zig: the LMONITOR_ZIG variable, "zig" on the PATH, or the "ziglang" Python package. Without it an exe that is newer than every source
file is taken as it is; an older one is refused."""
import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, HELPER = (os.path.join(ROOT, "native", d) for d in ("core", "helper"))
CSC = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), r"Microsoft.NET\Framework64\v4.0.30319\csc.exe")
PHONE = ("index.html", "app.css", "app.js", "nacl.js", "icon.png", "words.js", "map.js", "manifest.json", "icon-180.png", "icon-192.png", "icon-512.png", "mask-192.png", "mask-512.png", "chart.js", "more.js")      # the phone's page, inside the program (native/core/phone.h)
LIBS = "pdh bcrypt gdiplus gdi32 user32 advapi32 psapi shell32 powrprof iphlpapi setupapi ws2_32 ole32 oleaut32 uuid".split()


def version():
    return re.search(r'^\s*VERSION\s*=\s*"([\d.]+)"', open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8").read(), re.M).group(1)


def phone_file(name):
    """What the phone gets of a file of its page: the texts without the lines and spaces that only a reader of the source needs."""
    with open(os.path.join(CORE, "phone", name), "rb") as f:
        b = f.read()
    if not name.endswith((".js", ".css", ".html")):
        return b
    lines = (ln.strip() for ln in b.decode("utf-8").splitlines())
    return "\n".join(ln for ln in lines if ln and not ln.startswith("//") and not re.fullmatch(r"/\*((?!\*/).)*\*/", ln)).encode("utf-8")


def fresh(exe, sources):
    return os.path.exists(exe) and os.path.getmtime(exe) >= max(os.path.getmtime(s) for s in sources)


def zig():
    z = os.environ.get("LMONITOR_ZIG") or shutil.which("zig")
    if z and os.path.isfile(z):
        return [z]
    ok = subprocess.run([sys.executable, "-m", "ziglang", "version"], capture_output=True).returncode == 0
    return [sys.executable, "-m", "ziglang"] if ok else None


def rc(name, text, ver):
    n = ",".join((ver.split(".") + ["0"] * 4)[:4])
    return ('1 ICON "%s"\n' + ('2 ICON "../../assets/tray_dark.ico"\n3 ICON "../../assets/tray_light.ico"\n' + "".join('%d RCDATA "../../_build/phone/%s"\n' % (50 + i, f) for i, f in enumerate(PHONE)) if name.startswith("LmonitorCore") else "") + '1 VERSIONINFO\nFILEVERSION %s\nPRODUCTVERSION %s\nFILEOS 0x40004\nFILETYPE 1\n{\nBLOCK "StringFileInfo" {\nBLOCK "040904B0" {\nVALUE "CompanyName", "Lmonitor"\n'
            'VALUE "FileDescription", "%s"\nVALUE "FileVersion", "%s"\nVALUE "ProductName", "Lmonitor"\nVALUE "ProductVersion", "%s"\nVALUE "OriginalFilename", "%s"\nVALUE "LegalCopyright", "MIT License"\n}\n}\n'
            'BLOCK "VarFileInfo" {\nVALUE "Translation", 0x409, 1200\n}\n}\n') % ("../../assets/Lmonitor.ico", n, n, text, ver, ver, name)


def core(ver):
    exe = os.path.join(CORE, "LmonitorCore.exe")
    src = [f for p in ("*.h", "core.cpp", "IntelMSR.bin", "nacl/*", "phone/*") for f in glob.glob(os.path.join(CORE, p))] + [os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), os.path.join(ROOT, "tools", "build_core.py")] + glob.glob(os.path.join(ROOT, "assets", "*.ico"))
    lag = bool(os.environ.get("LMONITOR_LAGLOG"))
    if fresh(exe, src) and (b"core_before.log".decode().encode("utf-16-le") in open(exe, "rb").read()) == lag:
        return exe
    z = zig()
    if not z:
        raise SystemExit("LmonitorCore.exe is older than its source and there is no compiler: python -m pip install ziglang, or set LMONITOR_ZIG")
    small = os.path.join(ROOT, "_build", "phone")
    os.makedirs(small, exist_ok=True)
    for n in PHONE:
        with open(os.path.join(small, n), "wb") as f:
            f.write(phone_file(n))
    with open(os.path.join(CORE, "app.rc"), "w", encoding="ascii", newline="\n") as f:
        f.write(rc("LmonitorCore.exe", "Lmonitor", ver))
    subprocess.run(z + ["c++", '-DCORE_VERSION="%s"' % ver] + ["-DLAG_LOG"] * lag + [ "-target", "x86_64-windows-gnu", "-O2", "-s", "-fno-exceptions", "-fno-rtti", "-municode", "-Wl,--subsystem,windows", "-ffunction-sections", "-Wl,--gc-sections", "core.cpp", "app.rc", "-x", "c", "nacl/tweetnacl.c",
                        "-o", "LmonitorCore.exe"] + ["-l" + x for x in LIBS], cwd=CORE, check=True)
    return exe


def helper():
    exe, src = os.path.join(HELPER, "LmonitorSensors.exe"), os.path.join(HELPER, "Helper.cs")
    if not fresh(exe, [src, os.path.join(ROOT, "assets", "Lmonitor.ico")]):
        subprocess.run([CSC, "/nologo", "/optimize+", "/platform:x64", "/target:winexe", "/out:LmonitorSensors.exe", "/win32icon:" + os.path.join(ROOT, "assets", "Lmonitor.ico"),
                        "/reference:" + os.path.join(ROOT, "third_party", "LibreHardwareMonitorLib.dll"), "Helper.cs"], cwd=HELPER, check=True)
    return exe


def main(args):
    ver = version()
    for exe in (core(ver), helper()):
        if args:
            shutil.copy2(exe, args[0])
        print("%s  %d KB  for %s" % (os.path.basename(exe), os.path.getsize(exe) // 1024, ver))


if __name__ == "__main__":
    main(sys.argv[1:])
