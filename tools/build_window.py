"""Builds LmonitorWindow.exe (native/window: the window without Python) with Qt for LLVM-MinGW.

    python tools/build_window.py [folder] [--test base]        (default: _build/window; --test: the small program that compares one part with the Python code)
    python tools/build_window.py folder --release              Lmonitor.exe as it is installed: with its own name (tools/pack_window.py puts the rest beside it)

LMONITOR_QT: the folder of Qt 6.12 llvm-mingw with its compiler (bin/moc.exe, bin/clang++.exe). Nothing is installed or downloaded here."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "native", "window")
QT = os.environ.get("LMONITOR_QT", r"D:\App\Qt")
VERSION = '-DLM_VERSION="%s"' % __import__("build_core").version()      # from appinfo.py, as for the core
MODULES = "Core Gui Qml Quick".split()
LIBS = ["-lQt6" + m for m in MODULES] + ["-luser32", "-ladvapi32", "-lsetupapi", "-lole32", "-lshell32", "-luuid", "-liphlpapi", "-lws2_32", "-lpowrprof", "-lversion", "-ltdh", "-lwinhttp", "-ldwmapi", "-ldxgi", "-ld3d11"]
DATA = {"tables.json": "native/window/tables.json", **{n: "lmonitor/data/" + n for n in ("chassis.json", "gpu_looks.json", "gpu_specs.json", "tour.json", "whatsnew.json")}}      # inside the exe


MANIFEST = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="%s" uiAccess="false"/></requestedPrivileges></security></trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application>
  <dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency>
</assembly>
"""


def resource(tool, out, name, admin):
    """The icon, the version and what the program asks of Windows, inside the exe."""
    import build_core
    ver = build_core.version()
    with open(os.path.join(out, "app.manifest"), "w", encoding="utf-8") as f:
        f.write(MANIFEST % ("requireAdministrator" if admin else "asInvoker"))
    with open(os.path.join(out, "app.rc"), "w", encoding="ascii") as f:
        f.write(build_core.rc(name, "Lmonitor", ver).replace("../../assets", os.path.join(ROOT, "assets").replace("\\", "/")) + '1 24 "%s"\n' % os.path.join(out, "app.manifest").replace("\\", "/"))
    subprocess.run([tool("llvm-windres.exe"), os.path.join(out, "app.rc"), os.path.join(out, "app.o")], check=True)
    return os.path.join(out, "app.o")


def start(out):
    """LmonitorStart.exe (native/start): stands alone in Program Files, so nothing it needs may lie beside it."""
    exe, tool = os.path.join(out, "LmonitorStart.exe"), lambda n: os.path.join(QT, "bin", n)
    subprocess.run([tool("clang++.exe"), "-std=c++20", "-O2", "-s", "-static", "-municode", "-mwindows", "-Wall", "-Wno-misleading-indentation", os.path.join(ROOT, "native", "start", "start.cpp"), resource(tool, out, "LmonitorStart.exe", False), "-o", exe,
                    "-ladvapi32", "-lshell32", "-lole32", "-luuid"], check=True)
    return exe


def main():
    args = sys.argv[1:]
    release = "--release" in args
    test = args.pop(args.index("--test") + 1) if "--test" in args else ""
    args = [a for a in args if a not in ("--test", "--release")]
    out = os.path.abspath(args[0]) if args else os.path.join(ROOT, "_build", "window")
    os.makedirs(out, exist_ok=True)
    tool = lambda n: os.path.join(QT, "bin", n)
    if not os.path.isfile(tool("moc.exe")):
        sys.exit("no Qt in %s (LMONITOR_QT)" % QT)
    subprocess.run([sys.executable, os.path.join(SRC, "contract.py"), os.path.join(SRC, "contract.json"), os.path.join(out, "contract.h")], check=True)
    subprocess.run([tool("moc.exe"), os.path.join(out, "contract.h"), "-o", os.path.join(out, "moc_contract.cpp")], check=True)
    inc = ["-I" + out, "-I" + SRC, "-I" + os.path.join(QT, "include")] + ["-I" + os.path.join(QT, "include", "Qt" + m) for m in MODULES]
    with open(os.path.join(out, "data.qrc"), "w") as f:            # the fixed tables of the program
        f.write('<RCC><qresource prefix="/">%s</qresource></RCC>' % "".join('<file alias="%s">%s</file>' % (n, os.path.join(ROOT, p).replace("\\", "/")) for n, p in DATA.items()))
    subprocess.run([tool("rcc.exe"), os.path.join(out, "data.qrc"), "-o", os.path.join(out, "data.cpp")], check=True)
    if test:
        exe = os.path.join(out, "test_%s.exe" % test)
        subprocess.run([tool("clang++.exe"), "-std=c++20", "-O1", "-Wall", "-Wno-misleading-indentation", "-DQT_NO_KEYWORDS", VERSION, *inc, os.path.join(SRC, "test_%s.cpp" % test), os.path.join(out, "data.cpp"), "-o", exe, "-L" + os.path.join(QT, "lib"), *LIBS], check=True)
        return print(exe)
    exe = os.path.join(out, "Lmonitor.exe" if release else "LmonitorWindow.exe")
    subprocess.run([tool("clang++.exe"), "-std=c++20", "-O2", "-s", "-mwindows", "-Wall", "-Wno-misleading-indentation", "-DQT_NO_KEYWORDS", VERSION, *inc, os.path.join(SRC, "main.cpp"), os.path.join(out, "moc_contract.cpp"), os.path.join(out, "data.cpp"),
                    resource(tool, out, os.path.basename(exe), False), "-o", exe, "-L" + os.path.join(QT, "lib"), *LIBS], check=True)
    print("%s  %d KB" % (os.path.basename(exe), os.path.getsize(exe) // 1024))


if __name__ == "__main__":
    main()
